# NL-SHADE-LBC: implementation and paper reproduction

An English-only workflow for studying and reproducing Stanovov et al. (2022), *NL-SHADE-LBC algorithm with linear parameter adaptation bias change for CEC 2022 Numerical Optimization*. It includes all six methods from the paper's comparison: **NL-SHADE-LBC, NL-SHADE-RSP, L-SHADE-RSP, MLS-LSHADE, MadDE, and APGSK-IMODE**.

Four optimizers use original C++ source through generated adapters. MadDE and APGSK-IMODE use source-based NumPy ports. Every method uses the same official CEC 2022 C++ benchmark and data. Original sources are downloaded locally with SHA-256 verification; upstream code is not silently relicensed or republished.

**Start here: [Reproduce_NL_SHADE_LBC.ipynb](Reproduce_NL_SHADE_LBC.ipynb).** The notebook prepares the tools, checks the benchmark, runs/resumes experiments, and displays results, paper-reference comparisons, convergence curves, and statistics. Its default profile is a small smoke run. Read [implementation provenance and known differences](docs/PROVENANCE.md) and [hyperparameters](docs/HYPERPARAMETERS.md) before interpreting results.

## Setup and execution

Use Python 3.10+ and a C++17 compiler. This project was validated on Windows x64 with Python 3.14.6. `requirements-tested.txt` records the tested package versions; `requirements.txt` provides more portable minimum requirements.

```powershell
python -m pip install -r requirements.txt
python tools/setup_environment.py
jupyter notebook Reproduce_NL_SHADE_LBC.ipynb
```

If needed, setup installs Zig 0.15.2 under `.tools/` in this project. A first build needs internet access to obtain the official source archives and compiler; subsequent matching builds reuse the local files. GCC and Clang are also supported, or set `CXX` to your compiler executable. The APGSK reference RAR needs a RAR-capable `tar`/archive tool for extraction; Windows' bundled `tar` was used here.

The same workflow is available from the terminal:

```powershell
python -m reproduction run --config configs/smoke.json
python -m reproduction analyze results/smoke
python -m reproduction run --config configs/paper.json --workers 4
python -m reproduction analyze results/paper
```

## Experiment profiles

| Profile | Methods / cases | Runs per case | Evaluation budget | Purpose |
|---|---|---:|---|---|
| `smoke` | Six methods, F1-F12, 10D and 20D | 1 | 2,000 | Execution and accounting checks |
| `pilot` | Six methods, F1/F4/F9/F12, 10D | 3 | 200,000 | Small repeated experiment at the paper's 10D budget |
| `full_budget_check` | Six methods, F1-F12, 10D and 20D | 1 | 200,000 / 1,000,000 | Full-budget execution coverage; no multi-run inference |
| `lbc_paper` | NL-SHADE-LBC, F1-F12, 10D and 20D | 30 | 200,000 / 1,000,000 | Reproduce the target algorithm's 24 result rows |
| `paper` | Six methods, F1-F12, 10D and 20D | 30 | 200,000 / 1,000,000 | Complete 4,320-job comparison, 2.592 billion optimization evaluations |

Set `PROFILE` in the notebook or use the corresponding JSON configuration. Use a new output directory/label after changing the protocol or implementation. An unchanged experiment resumes verified completed jobs; interrupted or failed jobs restart from their recorded seeds. Worker count can change without altering scientific settings.

The workflow records all actual evaluations, including initialization and DSCG local search, stops at the exact budget, and stores 16 convergence checkpoints. Saved solutions are independently re-evaluated after optimization. Runs are isolated in separate processes to avoid sharing the benchmark's global state.

## Outputs and validation

`results/<label>/` contains `manifest.json`, run-level `runs.csv`, per-job results, traces, and solution vectors. Its `analysis/` directory contains summary tables, paper-reference differences, Mann-Whitney tests with and without speed tie breaking, Friedman ranks, completeness status, and convergence PNGs. Raw generated data is ignored by Git; the validation report and portable evidence snapshots describe what was actually executed.

```powershell
python -m pytest -q
python tools/check_benchmark.py
```

The tests cover all 24 benchmark optima, scalar/batch agreement, donor constraints, deterministic runs, exact evaluation counts, saved-solution integrity, and statistical calculations. The separate cross-check script also compares the official C++ evaluator against the independently distributed official Python reference and records any reference errors explicitly.

**Reproduction limits:** the released LBC code differs from the paper in selective pressure and other details; an optional `NL-SHADE-LBC-paper-rank` variant changes only its rank coefficient. The source MATLAB ports have not been compared by execution against MATLAB/Octave. The paper's Table VI contains an inconsistent 10D F2 row, and its exact Friedman/tie-breaking code is unavailable. These issues are documented and never converted into claims of exact replication. Published parameter settings are preserved in the main experiment; later tuning results are documented separately.

See [the validation report](docs/VALIDATION.md) for completed runs, observed results, and remaining limitations.

## Algorithm introduction

The following accessible overview explains the method before its implementation details.

## What problem does the algorithm solve?

Suppose we want to find values for several variables that minimize a function. For example, the minimum of `f(x, y) = x^2 + y^2` occurs at `x = y = 0`. Real problems often involve many variables, making the best solution much harder to find.

**NL-SHADE-LBC is an optimization algorithm for continuous variables.** It only needs objective function values and does not use derivatives. The paper considers single-objective problems with lower and upper bounds on each variable. The method is stochastic and does not guarantee that it will find the global optimum.

## The basic idea: improve several solutions at once

The method belongs to the **Differential Evolution (DE)** family. It starts with a set of random candidate solutions called a **population**. Each candidate is a vector containing values for all the variables.

To create a new candidate, the algorithm uses differences between existing solutions. It then compares the new candidate with the current solution and keeps the better one.

## What happens during one iteration?

1. **Sort the population:** Rank candidates by their objective values; lower is better.
2. **Sample parameters:** Choose `F` and `Cr` using a memory of previously successful parameter values.
3. **Mutation:** Construct a new vector using the current solution, a good solution, and the difference between two other solutions.
4. **Crossover:** Combine components of the current solution and the new vector, taking at least one component from the new vector.
5. **Handle bounds:** Retry candidate generation up to 100 times when bounds are violated. If necessary, repair an invalid component by placing it halfway between the corresponding component of the current solution and the violated bound. This is called **midpoint repair**.
6. **Selection:** If the trial solution is better, it replaces the current solution. Record the successful parameters and add the replaced solution to the **archive**.
7. **Update:** Update the parameter memory and reduce the population size and archive capacity.

This process continues until the **function evaluation budget**, the allowed number of objective function evaluations, is exhausted. The algorithm returns the best solution found.

The main mutation rule, called **current-to-pbest**, is:

```text
v = x + F * (x_pbest - x) + F * (x_r1 - x_r2)
```

Here, `x` is the current solution and `v` is the new vector. The first difference moves the search toward a good candidate (`x_pbest`); the second introduces a varied search direction. The algorithm selects `x_r1` from the population and `x_r2` from either the population or the archive.

## What makes NL-SHADE-LBC different?

Its full name is **Non-Linear population size reduction Success-History Adaptive Differential Evolution with Linear Bias Change**. The name highlights three main ideas:

- **SHADE: learn from successful parameters.** `F` controls the scale of the differences used in mutation, while `Cr` controls the probability of taking each component from the new vector. Successful parameter values are summarized in memory, with larger improvements receiving more weight. Future parameter values are sampled using this memory.
- **NL: reduce the population nonlinearly.** As the evaluation budget is consumed, weaker candidates are gradually removed. The aim is to begin with a broader search and continue with a smaller population. The reduction rate is not constant.
- **LBC: change the bias of parameter adaptation.** A generalized **Lehmer mean** summarizes successful parameter values. Its preference for smaller or larger values changes as the search progresses. Both the successful values and the stage of the search therefore affect memory updates. LBC refers to this changing bias, rather than a direct linear change in `F` or `Cr` themselves.

A few other details matter:

- **Archive:** Stores replaced solutions so they can contribute to new search directions. When the archive is nonempty, `x_r2` is selected from it with a probability of 50%. Once the archive is full, replacement depends on solution quality and random selection.
- **Rank-based selection:** When `x_r2` is selected from the population, better candidates have a higher selection probability. This preference does not apply when selecting from the archive.
- **Choosing a good guide:** `x_pbest` is not necessarily the best candidate. It is selected from a group of top candidates. This group grows from 20% to 30% of the population and contains at least two candidates.

## What results does the paper report?

The paper evaluates the method on 12 CEC 2022 functions in 10 and 20 dimensions, using 30 independent runs. In the Friedman ranking, it achieves the best rank among the compared methods for the 10-dimensional setting and overall; MLS-LSHADE ranks better in the 20-dimensional setting. These results have not yet been reproduced in this project.

## Reference

Vladimir Stanovov, Shakhnaz Akhmedova, Eugene Semenkin (2022). *NL-SHADE-LBC algorithm with linear parameter adaptation bias change for CEC 2022 Numerical Optimization*. IEEE Congress on Evolutionary Computation.

[Read the paper via DOI](https://doi.org/10.1109/CEC55065.2022.9870295)

This introduction is based on Sections II-IV of the paper. The executable implementation and its source-specific differences are documented above.
