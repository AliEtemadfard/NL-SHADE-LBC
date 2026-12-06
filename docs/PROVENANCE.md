# Sources, implementation provenance, and reproduction limits

All repository documentation, notebook cells, messages, and new code are in English.

## Primary sources found

| Component | Primary source | Local reference after setup | Executed implementation |
|---|---|---|---|
| NL-SHADE-LBC | [Official CEC 2022 archive](https://github.com/P-N-Suganthan/2022-SO-BO/blob/main/2022-Full-Download.zip) | `external/cec2022_full/2022-SO-BO-main/Codes_of_Top_ranked_Algorithm/NL-SHADE-LBC/` | Original C++ search code through a generated adapter |
| NL-SHADE-RSP | [Official CEC 2021 top-method archive](https://github.com/P-N-Suganthan/2021-SO-BCO/blob/main/Codes-of-top-methods%20(1).zip) | `external/cec2021/Codes-of-top-methods/NL-SHADE-RSP/E-0125-code/` | Original C++ search code, connected to CEC 2022 |
| L-SHADE-RSP | [Author's repository](https://github.com/VladimirStanovov/LSHADE-RSP/tree/82334c57a2e25627feed5db7ef3701d49d559042) | `downloads/lshade_rsp.cpp` | Original author C++ code at the pinned commit, connected to CEC 2022 |
| MLS-LSHADE | [Official CEC 2021 top-method archive](https://github.com/P-N-Suganthan/2021-SO-BCO/blob/main/Codes-of-top-methods%20(1).zip) | `external/cec2021/Codes-of-top-methods/MLS_LSHADE-codes/codes/MLS-LSHADE/` | Original C++ population search, DSCG local search, and restart logic |
| MadDE | [Authors' repository](https://github.com/subhodipbiswas/MadDE), distributed in the official CEC 2021 archive above | `external/cec2021/Codes-of-top-methods/MadDE-main/MadDE-main/MadDE/` | NumPy source-based port in `reproduction/python_algorithms.py` |
| APGSK-IMODE | Official CEC 2021 top-method archive above | `external/cec2021/APGSK_IMODE Code/` | NumPy source-based port of the hybrid scheduler, IMODE, APGSK, and donor helpers |
| Benchmark | [Official CEC 2022 C/C++ package](https://github.com/P-N-Suganthan/2022-SO-BO/blob/main/CEC2022.zip) and [technical report](https://github.com/P-N-Suganthan/2022-SO-BO/blob/main/CEC2022%20TR.pdf) | `external/benchmark/CEC2022/C-Code/` | Same official C++ evaluator and shift/rotation/shuffle data for every method |

The exact downloaded bytes are pinned by SHA-256 in `sources.lock.json`. Setup rejects changed archives. Original files remain under ignored `external/` and `downloads/`; they are not silently relicensed or republished as this project's own source. Upstream attribution remains in the downloaded code. The repository supplies the retrieval, adapters, ports, configuration, analysis, tests, and notebook needed to run them locally.

## Scientific references

- Stanovov, Akhmedova, and Semenkin (2022). *NL-SHADE-LBC algorithm with linear parameter adaptation bias change for CEC 2022 Numerical Optimization*. [DOI](https://doi.org/10.1109/CEC55065.2022.9870295).
- Stanovov, Akhmedova, and Semenkin (2021). *NL-SHADE-RSP algorithm with adaptive archive and selective pressure for CEC 2021 numerical optimization*. [DOI](https://doi.org/10.1109/CEC45853.2021.9504959).
- Stanovov, Akhmedova, and Semenkin (2018). *LSHADE Algorithm with Rank-Based Selective Pressure Strategy for Solving CEC 2017 Benchmark Problems*. [DOI](https://doi.org/10.1109/CEC.2018.8477977).
- Cuong, Bao, and Binh (2021). *A Multi-start Local Search Algorithm with L-SHADE for Single Objective Bound Constrained Optimization*. Technical report; original source distributed by the CEC organizers.
- Biswas, Saha, De, Cobb, Das, and Jalaian (2021). *Improving Differential Evolution through Bayesian Hyperparameter Optimization*. [DOI](https://doi.org/10.1109/CEC45853.2021.9504792).
- Mohamed, Hadi, Agrawal, Sallam, and Mohamed (2021). *Gaining-Sharing Knowledge Based Algorithm with Adaptive Parameters Hybrid with IMODE Algorithm for Solving CEC 2021 Benchmark Problems*. [DOI](https://doi.org/10.1109/CEC45853.2021.9504814).

## Released code versus the paper

1. **Selective pressure:** Section III describes `exp(-4 * rank / NP)`. The released LBC code uses `exp(-rank / NP)`. The primary `NL-SHADE-LBC` entry preserves the release; `NL-SHADE-LBC-paper-rank` changes only that coefficient. It is an ablation, not a fully corrected paper-specification implementation.
2. **Bias schedule:** Equation (13) prints a rounding operation. The release interpolates the Lehmer powers continuously. The primary adapter preserves the release.
3. **Resampling memory:** On repeated LBC proposals, the release uses the memory index left by the preceding parameter-generation loop. This source behavior is retained.
4. **Population removal:** The released LBC/RSP removal loop does not decrement its local population-size argument after each removal. The primary native adapters retain its numerical behavior rather than replace it with an independently designed implementation.
5. **Threshold:** The original LBC result recorder uses `10E-8`, which equals `1e-7`. This workflow retains raw objective values and applies the CEC report's `1e-8` reporting/target threshold consistently to all methods. It does not change the LBC search operators.
6. **Reference table:** Table VI's 10D F2 row reports worst error `0`, yet mean `0.133` and standard deviation `0.716`. This is internally inconsistent. `reference/paper_lbc_results.csv` preserves the published entries and analysis flags that row. Rounded zero variance or extrema elsewhere should also not be treated as exact raw data.
7. **Statistical code:** The paper specifies normal-approximation Mann-Whitney testing at `alpha=0.01`, but does not publish sufficient detail to uniquely reconstruct its tie breaking and Friedman blocking. Error-only U tests and zero-error speed-tie U tests are both exported. Standard Friedman testing on per-function mean errors is explicitly labeled separately; its ranks are not asserted to reproduce Table II.

## Adapter changes

Run setup before launching an experiment. Do not rebuild or refresh benchmark files while another experiment is active.

The native build generator replaces only the experiment entry point, suite connection, and obsolete recording with an independent evaluation hook. It removes the unused Windows header and replaces nonportable aggregate headers. It embeds the input-data path. It corrects `delete Weights` to `delete[] Weights` in L-SHADE-RSP's weighted-mean function to avoid undefined deallocation behavior. Original `Clean()` routines with unsafe deallocations are not called; each run is a short-lived isolated process. Native RNG engines are seeded explicitly for each job.

**MLS-LSHADE bound correction:** a full-budget check of the released code on F8 in 10D, seed `1568597544`, proposed coordinate `102.225286` after 129,515 evaluations. One DSCG extrapolation path omits clipping. The primary `MLS-LSHADE` adapter clips scalar local-search proposals to [-100,100] before evaluation, consistent with the clipping already present on most DSCG paths. It counts and reports these repairs as `bound_repairs`. The additional `MLS-LSHADE-source` entry preserves the uncorrected search and explicitly fails if it attempts an out-of-bounds query. This correction can change results; the primary comparison is therefore a documented bounds-corrected reproduction, not the untouched MLS executable.

The evaluator records every actual call, including calls inside DSCG, and stops at the exact shared budget. In the native code it throws a control exception before any extra call. In the NumPy ports the final batch is partial and unevaluated trial entries cannot enter selection. This intentionally removes source accounting overshoot and MLS-LSHADE's local-search undercounting. Consequently a strict-budget result can differ from a competition program that overspends its stated budget.

Every saved best solution is evaluated again outside the optimization budget as an integrity check. This verification call is recorded as verification work, not as information available to the optimizer.

## MATLAB port decisions

`MadDE` and `APGSK-IMODE` are implemented from the released MATLAB operators; they are not represented as the authors' original executables or as bitwise-validated MATLAB translations. This machine does not have MATLAB or Octave, so execution-level equivalence to those runtimes is **NOT TESTED**. NumPy's MT19937 draws and C++ standard-library distributions can differ from MATLAB and GCC 9.3 even with identical integer seeds.

Preserved source details include MadDE's unsorted `popold` archive insertion, clipped operator thresholds, MATLAB's all-elements interpretation of `if count_S ~= 0`, and APGSK's two-population cycles. APGSK's `updateArchive.m` writes `archive.Pop`, but IMODE reads `archive.pop`; the default port therefore preserves an empty active archive. The optional `archive_case_fix: true` setting enables an explicitly labeled exploratory fix. IMODE's random choice of bound handler, its lower-bound-based reflection formula, and its nonwrapping exponential crossover are retained. Shape ambiguities in MATLAB implicit expansion are expressed as per-individual F values in the port. The target-based hybrid early stop is disabled for the full-budget comparison, while first target-attainment FEs are saved.

The original paper's exact per-run seeds and postprocessing program were not supplied with the local PDF. This workflow uses recorded, schedule-independent seeds and fresh runs. It is a reproducible validation framework with identified differences, not a promise of exact numerical equality or proof of the paper's conclusions.

## Independent benchmark cross-check

The official Python evaluator was also downloaded separately. With the common C++ package's data, the unmodified Python loader matched 66/72 random-point checks; F8 failed because its shift file has extra rows and the Python loader attempted to assign an entire row to a scalar. The compatibility check flattens non-composition shift data so Python reads the same first D entries as C++, and corrects an unrelated dimensionality warning condition. No objective formula is changed. All 72 random-point checks then matched within the specified tolerance. The original error and adapted results are retained in the evidence snapshot.
