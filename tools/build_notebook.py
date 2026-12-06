"""Generate the English experiment control notebook from reviewable cell sources."""
from pathlib import Path
import nbformat as nbf

ROOT=Path(__file__).resolve().parents[1]
cells=[]
def md(text): cells.append(nbf.v4.new_markdown_cell(text.strip()))
def code(text): cells.append(nbf.v4.new_code_cell(text.strip()))

md('''
# Reproduce and inspect NL-SHADE-LBC

An executable control notebook for the experiments in Stanovov et al. (2022),
[DOI: 10.1109/CEC55065.2022.9870295](https://doi.org/10.1109/CEC55065.2022.9870295).

**Start with Run All using the default `smoke` profile.** Switch to `pilot` for a
small repeated experiment at the paper's 10D evaluation budget, or `paper` for
the complete 4,320-run protocol. Completed runs can be resumed with unchanged
settings and code. Smoke and pilot results cannot validate the full paper.

The workflow uses four original C++ optimizers and two source-based NumPy ports.
Read [provenance and known differences](docs/PROVENANCE.md) before interpreting
agreement or disagreement. MATLAB execution parity has not been tested.
''')
md('''
## 1. Locate the project and check the environment

Use Python 3.10 or later. Install the Python requirements into your chosen
environment with `python -m pip install -r requirements.txt` if needed. The
notebook uses its current kernel's interpreter for every subprocess.
''')
code('''
from pathlib import Path
import os, sys, json, subprocess, importlib.util
from IPython.display import display, Markdown, Image

ROOT = Path.cwd().resolve()
if not (ROOT / 'sources.lock.json').exists() and (ROOT.parent / 'sources.lock.json').exists():
    ROOT = ROOT.parent
assert (ROOT / 'sources.lock.json').exists(), 'Open this notebook from the project directory.'
os.chdir(ROOT)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
required = ['numpy', 'scipy', 'pandas', 'matplotlib', 'nbformat']
missing = [name for name in required if importlib.util.find_spec(name) is None]
assert not missing, f'Missing packages: {missing}. Install requirements.txt in this kernel environment.'
print('Project:', ROOT)
print('Python:', sys.executable)
print('Version:', sys.version.split()[0])
''')
md('''
## 2. Experiment controls

`smoke` covers all algorithms, functions, and dimensions with one run and only
2,000 evaluations per run. `pilot` uses F1, F4, F9, and F12 in 10D with three
seeds and 200,000 evaluations. `paper` uses all 12 functions in 10D/20D, 30
independent runs, and budgets of 200,000/1,000,000 respectively.

Choose a new `OUTPUT_LABEL` after changing the protocol or implementation.
Keep the label unchanged to resume completed jobs. Changing only `WORKERS` is
allowed. Set `RUN_EXPERIMENT=False` to analyze saved data without running again.
''')
code('''
PROFILE = 'smoke'       # 'smoke', 'pilot', 'full_budget_check', 'lbc_paper', or 'paper'
OUTPUT_LABEL = PROFILE
WORKERS = 4            # Independent CPU processes; no GPU is needed.
PREPARE_SOURCES = True
RUN_EXPERIMENT = True

assert PROFILE in ('smoke', 'pilot', 'full_budget_check', 'lbc_paper', 'paper')
CONFIG_PATH = ROOT / 'configs' / f'{PROFILE}.json'
config = json.loads(CONFIG_PATH.read_text())
config['label'] = OUTPUT_LABEL
config['workers'] = WORKERS
OUTPUT = ROOT / 'results' / OUTPUT_LABEL
jobs = len(config['algorithms']) * len(config['dimensions']) * len(config['functions']) * config['runs']
evaluations = sum(config['budgets'][str(d)] * len(config['algorithms']) * len(config['functions']) * config['runs'] for d in config['dimensions'])
display(Markdown(f'**Selected profile:** `{PROFILE}` | **Jobs:** {jobs:,} | **Objective evaluations:** {evaluations:,}'))
display(config)
''')
md('''
## 3. Prepare the original sources and native benchmark

The first setup downloads the checksum-pinned official archives. If no C++
compiler is available, it installs Zig 0.15.2 under this project's `.tools/`
directory. Generated adapters, executables, and benchmark data live in `build/`.
Subsequent setup calls reuse matching builds. No original PDF is published.
''')
code('''
if PREPARE_SOURCES:
    subprocess.run([sys.executable, '-B', 'tools/setup_environment.py'], cwd=ROOT, check=True)
subprocess.run([sys.executable, '-B', 'tools/restore_evidence.py'], cwd=ROOT, check=True)
assert (ROOT / 'build' / 'manifest.json').exists(), 'Run setup before experiments.'
source_lock = json.loads((ROOT / 'sources.lock.json').read_text())
display({name: record['sha256'] for name, record in source_lock.items()})
''')
md('''
## 4. Check the benchmark before optimization

Every method calls the same official CEC 2022 C++ evaluator and uses the same
rotation, translation, and permutation data. The following independent
sanity check evaluates the documented shifted optimum of all 24 cases.
''')
code('''
import numpy as np
import pandas as pd
from reproduction.benchmark import CEC2022, OPTIMA
from reproduction.native import BUILD

checks = []
for dimension in (10, 20):
    for function in range(1, 13):
        x = np.loadtxt(BUILD / 'input_data' / f'shift_data_{function}.txt').reshape(-1)[:dimension]
        actual = CEC2022(function, dimension)(x)[0]
        checks.append({'dimension': dimension, 'function': function, 'objective_at_optimum': actual,
                       'expected': OPTIMA[function-1], 'passed': bool(abs(actual-OPTIMA[function-1]) < 1e-8)})
checks = pd.DataFrame(checks)
assert checks.passed.all(), 'Benchmark validation failed; do not interpret optimization results.'
display(checks)
''')
md('''
## 5. Review the algorithm settings

The original paper keeps competitor settings unchanged, including MadDE's
CEC 2021 SUBHO tuning. [Hyperparameters and later tuning research](docs/HYPERPARAMETERS.md)
lists the source-selected values for every method. There is no established
universal optimal setting for all problems.

The released LBC code uses rank coefficient 1, while the paper describes 4.
`NL-SHADE-LBC-paper-rank` is available for a separately labeled ablation.
The APGSK archive-case fix is also optional and must be reported separately.
Neither is enabled in the primary `paper` configuration.
''')
code('''
settings = pd.DataFrame([
    ['NL-SHADE-LBC', 'Original C++', '23D -> 4', '20D', '0.5 / 0.9'],
    ['NL-SHADE-RSP', 'Original C++', '30D -> 4', '20D', '0.2 / 0.2'],
    ['L-SHADE-RSP', 'Original author C++', 'floor(75D^(2/3)) -> 4', '5', '0.3 / 0.8'],
    ['MLS-LSHADE', 'Original C++ with DSCG', '18D -> 4', 'round(0.06D^2)', '0.5 / 0.5'],
    ['MadDE', 'NumPy source-based port', '2D^2 -> 4', '10D', '0.2 / 0.2'],
    ['APGSK-IMODE', 'NumPy source-based port', '30D; 75:25 split', '15D (IMODE)', '0.5 / 0.5'],
], columns=['Algorithm', 'Implementation', 'Population', 'Memory', 'Initial F / CR'])
display(settings)
''')
md('''
## 6. Run or resume

All initialization and local-search objective calls count toward the budget.
The last generation can be partial. Sixteen exact evaluation checkpoints,
first target-attainment evaluations, best solutions, timings, hashes, and
per-job status are saved under `results/<label>/`. Completed jobs are reused
only when their protocol identity and artifact checksums still match.

The full protocol requests 2.592 billion optimization evaluations. Execution
time depends strongly on the method, function, compiler, and CPU. Start with
the pilot to obtain a measured runtime estimate. Statistical equivalence to
the original MATLAB runtimes is not implied by a successful run.
''')
code('''
if RUN_EXPERIMENT:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    effective_config = OUTPUT / 'requested_config.json'
    effective_config.write_text(json.dumps(config, indent=2) + '\\n')
    command = [sys.executable, '-B', '-m', 'reproduction', 'run', '--config', str(effective_config),
               '--output', str(OUTPUT), '--workers', str(WORKERS)]
    log_path = OUTPUT / 'execution.log'
    # The full console output is preserved while notebook output stays readable.
    with log_path.open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding='utf-8', errors='replace', bufsize=1,
                                   start_new_session=(os.name != 'nt'))
        try:
            for index, line in enumerate(process.stdout):
                log.write(line); log.flush()
                if index % 10 == 0 or 'failed' in line.lower() or 'Completed ' in line:
                    print(line.rstrip(), flush=True)
            return_code = process.wait()
        except KeyboardInterrupt:
            # Stop only this notebook's launched process and its descendants.
            if os.name == 'nt':
                subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True)
            else:
                import signal
                os.killpg(process.pid, signal.SIGTERM)
            raise
    assert return_code == 0, f'Experiment failed. Inspect {log_path} and per-job result.json/native.log.'
else:
    print('Execution disabled. Loading saved results only.')
''')
md('''
## 7. Check completeness before comparing results

A completed smoke/pilot is an execution check or preliminary experiment.
Only a completed `paper` configuration has the required count and budget;
even then, source differences and statistical evidence must be reviewed.
''')
code('''
from reproduction.analysis import analyze
report = analyze(OUTPUT)
display(report['status'])
display(report['runs'].groupby(['dimension', 'algorithm', 'status']).size().rename('jobs').reset_index())
assert report['status']['failed_jobs'] == 0, 'Failed jobs must be resolved before interpretation.'
''')
md('''
## 8. Final-error statistics and the paper's results

Statistics below use `error = best objective - documented optimum`; errors at or
below `1e-8` are reported as zero. Standard deviation is the population standard
deviation (`ddof=0`). The reference table contains rounded published summaries,
not reconstructed raw runs. Table VI's 10D F2 row is internally inconsistent
(worst 0 but positive mean and standard deviation), and is flagged explicitly.
''')
code('''
display(report['summary'])
comparison_columns = ['dimension','function','runs','mean_observed','mean_paper',
                      'mean_difference','std_observed','std_paper','paper_table_warning']
display(report['paper_comparison'][comparison_columns])
''')
md('''
## 9. Convergence curves

Lines show mean best-so-far error, shaded bands show the interquartile range,
and the logarithmic plotting floor is `1e-8`. The raw CSV values remain
unchanged. One-seed smoke curves do not measure run-to-run uncertainty.
''')
code('''
for dimension in config['dimensions']:
    display(Image(filename=str(OUTPUT / 'analysis' / f'convergence_D{dimension}.png')))
''')
md('''
## 10. Pairwise tests and rankings

Mann-Whitney U uses a tie-corrected normal approximation, two-sided alpha
0.01, and no continuity correction. Positive Z means LBC has lower errors.
Both error-only and zero-error speed-tie variants are exported because the
paper's exact tie-breaking code is unavailable. Tests require at least two
completed runs from both methods on matching run IDs. With 30 runs, review
the resulting wins/ties/losses against Table I.

Friedman output uses function blocks and mean final errors with conventional
1-based ranks. The paper's exact blocking is unspecified, so these results
must not be described as a direct reconstruction of its Table II. The tests
are descriptive in the pilot; no blanket claim follows from a small P value.
''')
code('''
if report['pairwise'].empty:
    print('Not enough independent runs for pairwise inference. Use pilot or paper.')
else:
    display(report['pairwise'])
    display(pd.read_csv(OUTPUT / 'analysis' / 'wins_ties_losses.csv'))
display(report['ranks'])
display(json.loads((ROOT / 'reference' / 'paper_comparisons.json').read_text()))
''')
md('''
## 11. Export and inspect a solution

Raw per-run artifacts, analysis CSV tables, and PNG curves are already saved.
The following re-evaluates one saved vector. This is a verification call after
optimization, not an additional search evaluation available to the algorithm.
''')
code('''
row = report['runs'].query("status == 'complete'").iloc[0]
solution_path = OUTPUT / 'raw' / row.algorithm / f'D{int(row.dimension)}' / f'F{int(row.function):02d}' / f'run_{int(row.run):03d}' / 'solution.csv'
x = np.loadtxt(solution_path)
value = CEC2022(int(row.function), int(row.dimension))(x)[0]
assert np.isclose(value, row.best_value, rtol=1e-11, atol=1e-8)
print('Algorithm:', row.algorithm)
print('Saved solution:', solution_path)
print('Re-evaluated objective:', value)
print('Analysis directory:', OUTPUT / 'analysis')
''')
md('''
## 12. Inspect the saved full-budget evidence

The delivered evidence archive can be restored under `results/published/`.
It is kept separate from new runs. The following cell loads available completed
experiments without re-running them. A 30-run LBC experiment covers Tables
VI/VII; a one-seed six-method check covers execution at full budgets but does
not establish statistical superiority. Only the complete six-method 30-run
experiment can support the full comparative validation.
''')
code('''
for label in ('lbc_paper', 'full_budget_check', 'pilot'):
    saved = ROOT / 'results' / 'published' / label
    if not (saved / 'manifest.json').exists():
        saved = ROOT / 'results' / label
    if (saved / 'analysis' / 'status.json').exists():
        display(Markdown(f'### Saved evidence: `{label}`'))
        display(json.loads((saved / 'analysis' / 'status.json').read_text()))
        if label == 'lbc_paper':
            observed = pd.read_csv(saved / 'analysis' / 'paper_comparison.csv')
            display(observed[['dimension','function','runs','mean_observed','mean_paper',
                              'std_observed','std_paper','mean_difference','paper_table_warning']])
        else:
            display(pd.read_csv(saved / 'analysis' / 'summary.csv'))
''')
md('''
## Validation checklist for a completed paper run

- Confirm all 4,320 jobs completed and each received its exact budget.
- Inspect the per-function error distribution, target-attainment counts, and convergence.
- Compare the LBC mean/variance with the rounded Tables VI/VII values; retain mismatches.
- Inspect both U-test variants and the documented Friedman construction.
- Review code-versus-paper differences and the two unverified MATLAB port equivalences.
- Keep the primary results separate from rank-coefficient or archive-fix ablations.

Do not fabricate missing runs or treat a smoke run as validation of the paper.
''')

notebook=nbf.v4.new_notebook(cells=cells,metadata={
    'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
    'language_info':{'name':'python','version':'3.14.6'}})
nbf.validate(notebook)
nbf.write(notebook,ROOT/'Reproduce_NL_SHADE_LBC.ipynb')
print('Created Reproduce_NL_SHADE_LBC.ipynb')
