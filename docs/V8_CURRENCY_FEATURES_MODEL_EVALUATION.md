# V8 — NT$ canonical currency, income history, explainable model experiments

## Core accounting / currency rule

- **NT$ (TWD; `NTD` code in this UI) is the canonical unit for the UCI 2005 baseline model.** The frontend converts user-entered VND, USD or EUR to NT$ and submits NT$ values for `LIMIT_BAL`, `BILL_AMT*`, and `PAY_AMT*`.
- Central exchange rate snapshot dated **2026-11-08**, manually editable in `frontend/src/utils/exchangeRates.js`. Illustrative rates: 1 TWD = 780.542 VND, 1 USD = 25,582.5 VND, 1 EUR = 28,583 VND. Formula: `NTD = entered_amount × ntdPerUnit[currency]`.
- **Important:** conversion at 2026 spot FX does **not** adjust for inflation or purchasing power between 2005 Taiwan and contemporary Vietnam. This model is research/demo only; deployment on Vietnamese applicants needs properly labeled, representative local data and validation.
- No conversion for PAY status codes, age, percentages or identifying data.

## Personal contextual data

- Optional `income_history_6m` contains **six** numeric values, recent-first; same income currency as `income_currency`. Frontend shows average, coefficient of variation (CV), and advisory debt-to-income (DTI). Missing months are not silently substituted with zero.
- `occupation`, `employment_status`, `employment_months`, `monthly_debt_payment`, `recent_credit_score`, and score timestamp remain optional and **are not used by the active PD model**. Financial context is stored as JSON in the existing `predictions.applicant_context` column (migration 18). No additional migration needed for this optional list.
- Do not transform name, phone, address, hometown, gender, education or marital status into low but nonzero 'weights'. **Identity is excluded completely; protected/demographic attributes are excluded from the model feature list.** Group/fairness analysis is a separate, access-controlled process.
- A recent external credit score cannot be used until a consistent scale, provenance, recorded date, permissible usage, and labeled historical outcomes are available.

## Recency experiment

Reproduce from repository root:

```powershell
python -m scripts.train_v8_recency_ablation
```

Paired splits: `42, 7, 123, 2024, 99`. Comparison: XGBoost 35-feature reference vs 41-feature recency challenger, same hyperparameters and calibration split. Six extra features are computed from observed historic UCI repayment/balance data: recent 3-month average PAY status, old 3-month average, difference, recent delay count, recent utilization, recent payments total.

Results are in `outputs/v8/recency_ablation_5seed.csv`, `outputs/v8/recency_ablation_summary.csv`. This is a **retrospective ablation only**. Neither configuration can establish applicability to current Vietnamese customers without external validation. Do not switch active artifacts based on small test-set differences.

## Correct interpretation of SHAP

- For XGBoost raw-margin SHAP, values are in **log-odds**, not percentages of probability. Mean absolute SHAP is only a descriptive global ranking; related features can split attribution.
- Compare groups (recent vs old) using *out-of-sample* grouped SHAP or permutation importance, confidence intervals, and several seeds; do not force `PAY_1` importance artificially above old data, and do not impose arbitrary `<5%` targets.
- `hometown`, identity and marital status have no direct contribution if absent from the model inputs, though correlated proxies might still carry demographic signal. Audit subgroup performance and uncertainty separately.
- Baseline model remains active. Retraining the 41-feature challenger for deployment would require exporting a versioned, compatible preprocessor, scaler, model, calibrator and integrity manifest, plus a separate acceptance decision.

## Acceptance criteria before any future rollout

1. Pre-register PR-AUC / ROC-AUC / Brier / ECE, subgroup checks and operational constraints.
2. Train/calibration/test sets disjoint; temporal validation on newer data with labeled repayment outcomes; independent geography check.
3. Paired bootstrap confidence intervals for differences, drift analysis, reliability diagrams and fairness review.
4. Keep user account/identifying fields out of features; no fabricated income/employment labels or default predictions.
5. Fail closed on invalid currency, impossible income, or incompatible feature versions; never load untrusted joblib artifacts.
