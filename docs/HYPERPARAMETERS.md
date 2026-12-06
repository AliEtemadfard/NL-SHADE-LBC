# Published hyperparameters and tuning research

The primary experiment uses the released settings associated with the paper's comparison methods. The NL-SHADE-LBC paper explicitly says the competitors were not retuned for CEC 2022; MadDE keeps the CEC 2021 SUBHO-selected settings. Retuning only one method on the validation benchmark would answer a different question.

| Algorithm | Initial population | Minimum population | Memory | Initial F / CR memories | Other source settings |
|---|---:|---:|---:|---|---|
| NL-SHADE-LBC | `23D` | 4 | `20D` | `0.5 / 0.9` | Archive ratio 1; archive probability 0.5; p-best fraction 0.2 to 0.3; 100 resampling attempts; Cauchy/normal scale 0.1; generalized Lehmer `m=1.5`, F power 3.5 to 1.5, CR power 1 to 1.5 |
| NL-SHADE-RSP | `30D` | 4 | `20D` | `0.2 / 0.2` | Archive ratio 2.1; adaptive archive probability clipped to [0.1, 0.9]; nonlinear population reduction; mixed crossover and linear crossover-rate increase |
| L-SHADE-RSP | `floor(75D^(2/3))` | 4 | 5 | `0.3 / 0.8` | Archive ratio 1; archive probability 0.25; p-best fraction 0.085 to 0.17; additional fixed 0.9 memory slot; stage-dependent F/CR controls |
| MLS-LSHADE | `18D` | 4 | `round(0.06D^2)` | `0.5 / 0.5` | Archive ratio 2.6; p-best 0.11; stagnation window `50(D/10)^2`; DSCG step 4, tolerance `10^(-4D/10)`, reduction factor 0.75; local allowance `MaxFEs/D` |
| MadDE | `2D^2` | 4 | `10D` | `0.2 / 0.2` | SUBHO-selected p-best 0.18; q-crossover probability 0.01; archive ratio 2.3; three operators; clipped adaptive probabilities |
| APGSK-IMODE | `30D`, split 75% IMODE / 25% APGSK | 4 / 12 | IMODE `15D` | `0.5 / 0.5` | Cycle length 50; initial IMODE archive capacity `1.4 * NP_IMODE`; KF pool [0.1,1,0.5,1], KR pool [0.2,0.1,0.9,0.9]; negative KF -0.1 branch; initial pool probabilities [0.85,0.05,0.05,0.05]; adaptation weight 0.05 |

Values above come from the original sources linked in [PROVENANCE.md](PROVENANCE.md), not generic library defaults. They are published/source-selected settings, not mathematically proven globally optimal hyperparameters. Search did not establish a single independently verified optimum for all six methods on CEC 2022.

## Later tuning research

Biedrzycki (2024), *Revisiting CEC 2022 ranking: A new ranking method and influence of parameter tuning*, reports different LBC configurations for different scoring objectives. [Author manuscript and Table 7](https://staff.elka.pw.edu.pl/~rbiedrzy/publ/CEC22revisiting.pdf), [parameterized source](https://staff.elka.pw.edu.pl/~rbiedrzy/publ/sources.html), [DOI](https://doi.org/10.1016/j.swevo.2024.101623).

| Parameter | Default | Tuned for CEC score | Tuned for proposed score |
|---|---:|---:|---:|
| Population multiplier | 23 | 12 | 30 |
| Memory multiplier | 20 | 11 | 6 |
| Archive multiplier | 1 | 1.91 | 0.67 |
| Initial CR | 0.9 | 0.93 | 0.57 |
| Initial F | 0.5 | 0.65 | 0.12 |
| Minimum population | 4 | 11 | 9 |
| Archive probability | 0.5 | 0.46 | 0.57 |
| Initial p-best percentage | 20 | 37 | 33 |
| Final p-best percentage | 30 | 25 | 27 |
| Normal scale | 0.1 | 0.22 | 0.18 |
| Cauchy scale | 0.1 | 0.21 | 0.1 |
| Default CR after no success | 0.5 | 0.82 | 0.43 |
| Default F after no success | 0.5 | 0.8 | 0.53 |
| Initial F Lehmer power | 3.5 | 2.49 | 2.29 |
| Initial CR Lehmer power | 1 | 2 | 1.06 |
| Lehmer m | 1.5 | 2.55 | 0.53 |
| Final Lehmer power | 1.5 | 1.88 | 2.49 |

These later settings are research references, not replacements in `configs/paper.json`. They were optimized against different scores after the original paper and would confound its reproduction. The original source adapter retains its published constants; no later tuned configuration is silently applied.

## Optional new tuning

The JSON runner accepts separately labeled MadDE and APGSK-IMODE parameter overrides. Keep the primary configuration unchanged. Use separate training/validation functions and seeds, equal tuning budgets for each method, then evaluate the selected configuration on untouched cases. A favorable result on a reused CEC validation set is not independent confirmation.

Native source settings remain fixed for the primary algorithms. Named source modifications, such as `NL-SHADE-LBC-paper-rank`, must be evaluated and reported separately. This avoids turning a baseline's name into an undocumented collection of tuned variants.
