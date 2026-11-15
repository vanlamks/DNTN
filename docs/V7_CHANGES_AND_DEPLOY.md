# V7 – Late-fee calculator, FX snapshot and 5-seed research

## What changed

1. Separate, user-requested fixed fee calculation. Days late = 0 -> 0%; 1–29 -> 5%; >=30 -> 10% once; capped at 110% of principal. Input is principal plus days late, **not** the UCI PAY_ codes. Frontend: `frontend/src/components/OverdueCalculator.jsx`, `frontend/src/utils/overdue.js`; Python reference: `src/finance/overdue.py`.
2. FX reference snapshot from **2026-11-08**, editable only in `frontend/src/utils/exchangeRates.js`: `USD 25582.5 VND`, `EUR 28583 VND`, `NTD/TWD 780.542 VND`; `VND 1`. UI can input any supported currency; the existing ML feature form remains normalized to NT$ for compatibility. This is an indicative current-day conversion, NOT a reconstruction of the purchasing power or exchange rates in Taiwan in 2005. Each amount is labelled with source-date context; rates do not refresh automatically. Source: currency exchange-rate provider lookup in session 2026-11-08.
3. Exploratory XGBoost regularized challenger vs baseline: 5 paired seeds, isotonic probability calibration fit only on training-side calibration split, no demographics in credit features. Run `python -m scripts.train_v7_challenger --seeds 42 7 123 2024 99`. Output: `outputs/v7/challenger_5seed_detail.csv`, `challenger_5seed_summary.csv`, `challenger_protocol.json`. The champion model is **not automatically replaced**; testing and model selection on the same holdout could overfit.
4. Descriptive SHAP on 1,000 held-out seed-42 samples: `outputs/v7/shap_seed42_top_features.json`. SHAP values are in raw XGBoost log-odds, not percentage points, and do not imply causality. Last month's PAY_1 was the top individual feature. Run `python -m scripts.v7_shap_audit`.
5. 29 Python tests passed including boundary conditions for the overdue calculation; JS calculation checked via Node. Browser build remains unverified here because `npm ci` did not finish.

## Comparison (5-seed exploratory, mean)

| Metric | Baseline XGB | Regularized challenger |
|---|---:|---:|
| AUC | 0.783782 | 0.784039 |
| PR-AUC | 0.539525 | 0.541329 |
| Brier (lower better) | 0.134019 | 0.134110 |
| ECE (lower better) | 0.016608 | 0.018908 |

The challenger offers a *small* lift in ranking but slightly worse calibration. No claim of a statistically significant or universal improvement. The existing active artifact remains unchanged. Need independent holdout / repeated validation, fairness assessment, threshold decision, real local labelled outcomes and model governance before real-world use.

## Limitation that cannot be bypassed

The UCI 2005 data does **not** include exact late days, income, monthly business revenue, occupation, or an independent external credit score accompanied by a default outcome. Therefore the additional fields saved by V6 and the new fee rule are **not used for model training**; they cannot ethically or scientifically be introduced by making up data or labels. The model cannot be considered calibrated for present-day Vietnam just because currency values are converted.

## Deploy on Windows 11 / PostgreSQL 17

Extract V7 to a new folder. Preserve V6 and back up PostgreSQL. Copy `.env` **locally** (never into ZIP/git); activate your Python 3.13 environment and install requirements. Existing Alembic head **remains `0018_context`**, no new schema changes in V7. Do not run migrations unless upgrading a V5 DB; if still at revision 17: `python -m alembic upgrade head`. Verify `python -m alembic current`.

Build frontend locally:

```powershell
cd frontend
npm ci
npm run build
Test-Path .\dist\index.html
npm run dev
```

Return to repository root in another terminal for `python -m uvicorn backend.main:app --port 8000`.

**Not done:** passing frontend Vite build in this environment; promoting a new artifact; live FX auto-refresh; legal review of 5%/10% credit fees; a migration on your own PostgreSQL; training on new customer fields with real labelled outcomes.
