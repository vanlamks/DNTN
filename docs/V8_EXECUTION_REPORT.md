# V8 execution report — 2026-11-09

Source: V7 provided ZIP. No PostgreSQL instance was modified, no Alembic migration executed, no model artifact auto-activated.

## Completed
- NT$ (`NTD`) as canonical currency in the frontend currency conversion module, dated exchange rate snapshot retained; FX roundtrip test passed in Node 22.
- Added optional six-month income history to applicant context API and form; display estimated average, CV and DTI. Context remains optional JSON (no schema migration).
- Added six historical repayment recency features in separate *experimental* module; demographic and identity fields explicitly forbidden in candidate feature list.
- Trained/evaluated 5 paired seeds × 2 XGBoost configurations on historical Taiwan data, using disjoint training, calibration and test sets.
- 33/33 Python tests passed; `node --check` passed on exchange-rate module.

## Quantitative test results (mean over paired five seeds)
| Model | AUC | PR-AUC | Brier | ECE |
|---|---:|---:|---:|---:|
| Baseline 35 | 0.783782 | 0.539525 | 0.134019 | 0.016608 |
| Recency 41 | 0.782966 | 0.540521 | 0.134189 | 0.015210 |

The recency version improves PR-AUC and ECE slightly but decreases ROC-AUC and Brier. It does **not** establish uniform improvement, and therefore **was not activated**. Existing model calibration, SHAP interpretation, and registry are unchanged.

## Not completed / limitations
- Income, stability-of-employment and external credit score were NOT trained: there are no matched real delinquency labels for these attributes in the UCI dataset.
- No new model artifact activated, no database migration, no frontend full production build in this execution environment.
- SHAP percentages must not be imposed; existing model direct contribution of excluded identity/demographic variables is zero by construction; proxy disparities still require an audit.
- Historical Taiwanese NT$ denominated values and today's converted Vietnamese values are **not economically equivalent** without time/market adjustment.

Reproduce: `python -m scripts.train_v8_recency_ablation`; `python -m pytest -q`.
