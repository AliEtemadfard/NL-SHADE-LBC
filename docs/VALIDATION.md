# Validation report

Validation date: 2026-12-06. All results below are actual saved runs, not simulated paper values.

- Scientific unit/integration checks: **36 passed**.
- Fresh-kernel notebook execution: **12 code cells completed without errors**.
- All 24 documented shifted optima passed; native scalar and batch evaluations agreed.
- Independent official Python/C++ comparison: **72/72 random-point checks matched** after the documented data-loader compatibility adaptation.

## Completed experiments

| Profile | Completed jobs | Optimization evaluations | Evidence scope |
|---|---:|---:|---|
| smoke | 144 | 288,000 | All six methods on all 24 cases, diagnostic budget |
| pilot | 72 | 14,400,000 | Six methods, four 10D functions, three runs, full 10D budget |
| full_budget_check | 144 | 86,400,000 | All six methods on all 24 cases, one run, full budgets |
| lbc_paper | 720 | 432,000,000 | NL-SHADE-LBC on all 24 cases, 30 runs, full budgets |

**The complete six-method 30-run comparison has not been executed.** `configs/paper.json` and the notebook provide that 4,320-job experiment. The completed 30-run target-algorithm experiment covers the 24 rows in Tables VI/VII; the one-seed competitor check does not support comparative statistical claims.

## NL-SHADE-LBC versus the paper

Each observed row contains 30 independently seeded runs at the paper budget. Values are final errors; standard deviations use `ddof=0`. Published values are rounded. Numerical disagreement is retained, not repaired or described automatically as validation.

| D | Function | Observed mean | Paper mean | Observed std | Paper std |
|---:|---:|---:|---:|---:|---:|
| 10 | F1 | 0 | 0 | 0 | 0 |
| 10 | F2 | 0.132886 | 0.133 | 0.715613 | 0.716 |
| 10 | F3 | 0 | 0 | 0 | 0 |
| 10 | F4 | 1.16381 | 1.3 | 0.683489 | 0.778 |
| 10 | F5 | 0 | 0 | 0 | 0 |
| 10 | F6 | 0.204788 | 0.124 | 0.176019 | 0.125 |
| 10 | F7 | 0.0208033 | 0 | 0.112029 | 0 |
| 10 | F8 | 0.0714911 | 0.046 | 0.0535308 | 0.038 |
| 10 | F9 | 229.284 | 229 | 0 | 5.68e-14 |
| 10 | F10 | 100.128 | 100 | 0.0272297 | 0.0295 |
| 10 | F11 | 0 | 0 | 0 | 0 |
| 10 | F12 | 164.923 | 165 | 0.00337882 | 0.404 |
| 20 | F1 | 0 | 0 | 0 | 0 |
| 20 | F2 | 48.9448 | 47.3 | 0.75195 | 8.82 |
| 20 | F3 | 0 | 0 | 0 | 0 |
| 20 | F4 | 4.37833 | 4.45 | 1.24812 | 1.4 |
| 20 | F5 | 0 | 0 | 0 | 0 |
| 20 | F6 | 0.553526 | 0.636 | 0.645485 | 0.56 |
| 20 | F7 | 3.2853 | 2.58 | 6.69922 | 5.74 |
| 20 | F8 | 15.0784 | 16.5 | 7.46316 | 6.33 |
| 20 | F9 | 180.781 | 181 | 0 | 0 |
| 20 | F10 | 100.181 | 100 | 0.018893 | 0.0229 |
| 20 | F11 | 306.667 | 303 | 24.9444 | 18 |
| 20 | F12 | 237.963 | 239 | 3.85866 | 4.13 |

Table VI F2 in 10D is internally inconsistent: the reported worst error is zero while its mean and standard deviation are positive. That source row is preserved and flagged.

![Thirty-run LBC convergence in 10D](../artifacts/lbc_convergence_D10.png)

![Thirty-run LBC convergence in 20D](../artifacts/lbc_convergence_D20.png)

## Material interpretation limits

- The released LBC code uses rank coefficient 1; the paper describes 4. The primary result uses the release. The optional rank-4 variant changes only that coefficient.
- MLS-LSHADE required a bounds correction on a DSCG path. The source failure, its regression test, and the repair count are preserved. The unmodified source entry remains available for auditing.
- MadDE and APGSK-IMODE are source-based NumPy ports. MATLAB/Octave execution equivalence is NOT TESTED.
- Strict actual-call budgets remove source overshoot and local-search accounting errors. Seeds and standard-library random transforms differ from the original experiment.
- The paper does not fully specify its statistical tie breaking or Friedman blocking. Both U-test variants and a separately labeled standard Friedman construction are provided.
- Original parameter settings and later tuning findings are documented separately. No universal optimal setting is claimed.

## Inspect or rerun

Open [the notebook](../Reproduce_NL_SHADE_LBC.ipynb) and select the desired profile. The default `smoke` profile is inexpensive. Use `paper` for the full comparison and a new output label if code or scientific settings changed.

The checksum-verified [evidence archive](../artifacts/validated_results.zip) contains raw results, traces, best vectors, manifests, and derived tables. Run `python tools/restore_evidence.py` to inspect it under `results/published/`; the notebook does this automatically. New runs remain separate.

Source links, corrections, and port decisions are in [PROVENANCE.md](PROVENANCE.md); released and later tuned settings are in [HYPERPARAMETERS.md](HYPERPARAMETERS.md).
