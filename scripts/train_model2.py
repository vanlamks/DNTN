"""
Huấn luyện MODEL 2 trên Home Credit (application_train) và lưu vào models/v20/.
Chạy:  python scripts/train_model2.py --csv <application_train.csv|.parquet> [--nrows N]
Lưu: model2.joblib + model2_meta.json (AUC hold-out, logit trung bình để gộp). Cần numpy/pandas/scikit-learn/joblib.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402

from scripts.prepare_home_credit import load_application_train  # noqa: E402
from src.features.model2_features import BASE_FEATURES, FEATURES, build_features  # noqa: E402

OUT = ROOT / "models" / "v20"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--nrows", type=int, default=None)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    df = load_application_train(a.csv, a.nrows)
    X = build_features(df["monthly_income"], df["monthly_debt_payment"], df["housing_status"],
                       df["owns_car"], df["household_size"], df["num_dependents"],
                       df["employment_months"], df["credit_enquiries_12m"], df["car_age_years"])
    y = df["DEFAULT_OBSERVED"].to_numpy()
    # So sánh qua 3 seed: 8 biến gốc, 11 biến V21, và 16 biến V22 (thêm đặc trưng phát sinh).
    # Chỉ dùng bộ V22 nếu AUC trung bình thật sự cao hơn V21; nếu không thì giữ bộ 11 biến (báo cáo trung thực).
    cmp = {"seeds": [42, 7, 123], "auc_base8": [], "auc_v21": [], "auc_v22": []}
    sets = (("auc_base8", BASE_FEATURES[:8]), ("auc_v21", BASE_FEATURES), ("auc_v22", FEATURES))
    for sd in cmp["seeds"]:
        a_, b_, c_, d_ = train_test_split(X, y, test_size=0.2, random_state=sd, stratify=y)
        for key, cols in sets:
            mm = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0,
                                                min_samples_leaf=200, random_state=sd).fit(a_[cols], c_)
            cmp[key].append(round(float(roc_auc_score(d_, mm.predict_proba(b_[cols])[:, 1])), 4))
    for key, _ in sets:
        cmp["mean_" + key[4:]] = round(float(np.mean(cmp[key])), 4)
    use = FEATURES if cmp["mean_v22"] > cmp["mean_v21"] else BASE_FEATURES
    Xtr, Xte, ytr, yte = train_test_split(X[use], y, test_size=0.2, random_state=a.seed, stratify=y)
    model = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0,
                                           min_samples_leaf=200, random_state=a.seed)
    model.fit(Xtr, ytr)
    auc = float(roc_auc_score(yte, model.predict_proba(Xte)[:, 1]))
    lg = lambda q: np.log(np.clip(q, 1e-9, 1 - 1e-9) / (1 - np.clip(q, 1e-9, 1 - 1e-9)))  # noqa: E731
    p_tr = model.predict_proba(Xtr)[:, 1]
    meta = {
        "features": list(use), "n_train": int(len(Xtr)), "n_test": int(len(Xte)), "default_rate": float(y.mean()),
        "auc_holdout": auc, "seed_comparison": cmp, "mean_logit_train": float(lg(p_tr).mean()),
        "logit_p05": float(np.percentile(lg(p_tr), 5)), "logit_p95": float(np.percentile(lg(p_tr), 95)),
        "source": "Kaggle Home Credit Default Risk (application_train), random split 80/20",
        "caveat": "Dữ liệu vay tiêu dùng, không phải thẻ tín dụng; chỉ dùng biến có ở cả hai phía; random split; PD2 chỉ dùng để so với mức trung bình.",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, OUT / "model2.joblib")
    (OUT / "model2_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"AUC hold-out = {auc:.4f}; n_train = {len(Xtr)}; đã lưu vào {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
