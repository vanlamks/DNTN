# V10 Research Extension — reproducible ablation and SHAP stability

This is an **additive research script**; the active V10 prediction model, RBAC, database, and frontend are unchanged.

## Run (repo root)

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-boosting.txt
python -m pip install shap imbalanced-learn
python -m scripts.research_v11 --seeds 42 7 123 2024 99 --shap
python -m scripts.research_v11 --seeds 42 7 123 2024 99 --imbalance weight
python -m scripts.research_v11 --seeds 42 7 123 2024 99 --imbalance smote
python -m scripts.research_v11 --seeds 42 7 123 2024 99 --tune
```

Outputs: `outputs/research_v11/detail.csv`, `summary_mean_sd.csv`, `paired_deltas.csv`, `shap_global_all_seeds.csv`, `shap_stability.csv`, `shap_feature_stability.csv`, `protocol.json`.

**Important:** Each invocation overwrites the same output filenames. Copy/rename the output directory between imbalance/tuning runs if preserving all conditions. Never select production model based on test scores alone. The repeated-seed holdout is fixed, so seed SD describes model randomness, **not** variation across independent test cohorts. A truly prospective temporal/external validation cohort is not included.

Calibration uses an isolated split and isotonic regression. The reported F1/recall use a prespecified threshold 0.5. Global SHAP stability uses a fixed first-N test sample, and SHAP component attribution cannot be directly equated with original-feature attribution after PCA. Local SHAP customer-specific reporting and UI/RBAC wiring remain future work; no claims are made that they have been implemented.

**Leakage caveat:** The V10 `add_derived_features` function derives numeric features from each row and estimates training medians from fit data. However, if adding future feature-engineering steps with fitted statistics, those must be moved into a cross-validation-compatible transformer before hyperparameter tuning. This script currently runs selection/scaling/PCA/SMOTE inside the CV pipeline.

**Study scope:** This script uses the V10 original dataset and 35 non-demographic features. Income and external debts collected in V10 are context only and cannot be treated as validated model predictors.
