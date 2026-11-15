# V10 — Calibration & Drift Research Extension

## Scope

The extension does not activate production models, change PostgreSQL, or add real-time drift claims. It uses the existing `scripts.train_v4` feature contract and raw Taiwan 2005 dataset.

### Run (Windows PowerShell, repository root)

```powershell
.\.venv\Scripts\python.exe -m scripts.research_calibration_drift --algorithm logistic_regression
.\.venv\Scripts\python.exe -m scripts.plot_calibration_drift --algorithm logistic_regression
.\.venv\Scripts\python.exe -m pytest -q tests/test_research_calibration_drift.py
```

Repeat for `random_forest`, `xgboost`, `lightgbm` (optional dependencies for boosting). Set `--seed`, `--n-bins`, `--min-group`, `--sim-n`, and `--drift-features` for protocol variations. Store each protocol and output separately before rerunning the same algorithm with different seed, because the output directory is keyed by algorithm (otherwise overwritten). Run multiple seeds before drawing stable conclusions.

## Strict data partitioning

- Fixed stratified holdout (20%, random state 20261109).
- Training fit (80% of 80%) and independent calibration (20% of 80%, random state 20261110).
- Derived-feature medians from fit data only; scaler fitted on fit data only.
- Calibration: raw probabilities, Platt logistic sigmoid on logit base-model scores, Isotonic Regression. Both calibrators fit only on calibration split.
- Evaluate all variants on same untouched holdout. **Do not pick the best calibrator or tune binning based on final holdout**; select by inner validation for a paper-grade unbiased final test.
- This script intentionally does not vary PCA or feature selection. Those experiments remain in `scripts.research_v11`; extend to a nested protocol for joint PCA/calibration selection.

## Artifacts (CSV)

- `calibration_comparison.csv`: ROC-AUC, PR-AUC, Brier, ECE, event rate, average predicted PD for Raw/Platt/Isotonic.
- `reliability_bins.csv`: counts, mean predicted PD, observed event frequency, gap per fixed-width bin.
- `calibration_subgroups.csv`: same score metrics for sufficiently sized demographic audit groups (SEX, EDUCATION, MARRIAGE) **not included as predictors in V4 model**.
- `reliability_subgroup_bins.csv`: bin-level calibration within each subgroup. Empty bins retained; tiny counts require caution.
- `simulated_drift_features.csv`: PSI, two-sample KS and squared Jensen-Shannon divergence, reference-quantile bin edges; includes predicted PD shift.
- `simulated_stage_performance.csv`: per-stage ROC-AUC, PR-AUC, Brier, ECE.
- `protocol.json`: explicit split, feature and simulation details, warnings and hash.
- PNG after plotting: `reliability_raw.png`, `reliability_platt.png`, `reliability_isotonic.png`, `simulated_shift_brier.png`.

## Interpretation and limitations

- Stage A: resampled reference holdout; stage B: synthetic covariate shift sampling toward high `LIMIT_BAL`; stage C: synthetic higher event prevalence via case-mix resampling. `LIMIT_BAL` is credit limit, **not income**; income is absent from the trained feature set. Neither B nor C is an observed time period.
- A changed event rate and Brier score in stage C do **not** establish concept drift. Actual concept drift requires labeled chronological data and conditional relationship analysis, with due consideration of covariate/prior shift. Actual performance drift requires observed outcomes/time-indexed evaluation.
- PSI has no universally valid cutoff. KS/JSD indicate distribution shift but do not prove model decay.
- ECE depends on bin choice, and Brier also reflects outcome uncertainty. Report bin counts, uncertainty and prevalence alongside metrics.
- Platt / Isotonic selection must be on validation; unbiased estimate must use separate holdout or nested CV.
- Customer-level sensitive data must not be included in exported identifiable research examples. Subgroup counts, missing data and event rates must be inspected for reliability.
- Do not interpret these results as validated accuracy for new Vietnamese applicants or as automated lending decisions.
