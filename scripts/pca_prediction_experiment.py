"""
THÍ NGHIỆM PCA CHO BƯỚC DỰ BÁO: huấn luyện cùng một thuật toán trên (a) không gian gốc đã chuẩn hoá và
(b) không gian PCA (giữ >= ngưỡng phương sai), cùng split/tiền xử lý/seed, rồi so sánh AUC, KS, PR-AUC, thời gian.

PCA chỉ fit trên TẬP TRAIN (không rò rỉ). Chạy từ thư mục gốc:
  python scripts/pca_prediction_experiment.py [--seeds 42 7 123 2024 99]
Thuật toán: logistic (nhạy với đa cộng tuyến, nơi PCA có lý do giúp), random_forest, hist_gb (cây tăng cường
theo histogram, cùng họ LightGBM), mlp (mạng nơ-ron), và xgboost, lightgbm nếu đã cài (pip install xgboost lightgbm). Kết quả: outputs/pca_prediction/{results.json,results.csv}.
Không có kết luận định sẵn: báo đúng những gì đo được.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402

from src.config import CATEGORICAL_COLS, OUTPUTS_DIR, PCA_VARIANCE_THRESHOLD, STABILITY_SEEDS  # noqa: E402
from src.data.cleaning import clean_categorical_codes  # noqa: E402
from src.data.load_data import load_raw_data  # noqa: E402
from src.data.split import split_train_test  # noqa: E402
from src.features.feature_engineering import add_derived_features  # noqa: E402
from src.features.preprocessing import build_preprocessor, fit_transform_preprocessor  # noqa: E402
from src.validation.metrics import evaluate_model  # noqa: E402
from src.validation.statistical_tests import bootstrap_auc_diff_ci  # noqa: E402

OUT_DIR = OUTPUTS_DIR / "pca_prediction"
THRESHOLDS = [0.70, 0.80, PCA_VARIANCE_THRESHOLD, 0.95, 0.99]


def make_model(name: str, seed: int, spw: float):
    if name == "logistic":
        return LogisticRegression(max_iter=2000, class_weight="balanced", random_state=seed)
    if name == "hist_gb":
        return HistGradientBoostingClassifier(max_depth=4, learning_rate=0.06, max_iter=250, l2_regularization=1.0,
                                              class_weight="balanced", random_state=seed)
    if name == "xgboost":
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=250, max_depth=4, learning_rate=0.06, subsample=0.8, colsample_bytree=0.8,
                             scale_pos_weight=spw, eval_metric="auc", random_state=seed, n_jobs=-1)
    if name == "random_forest":
        from sklearn.ensemble import RandomForestClassifier
        return RandomForestClassifier(n_estimators=300, min_samples_leaf=5, max_features="sqrt",
                                      class_weight="balanced_subsample", n_jobs=-1, random_state=seed)
    if name == "lightgbm":
        from lightgbm import LGBMClassifier
        return LGBMClassifier(n_estimators=250, max_depth=4, learning_rate=0.06, subsample=0.8, subsample_freq=1,
                              colsample_bytree=0.8, scale_pos_weight=spw, random_state=seed, n_jobs=-1, verbose=-1)
    if name == "mlp":
        from sklearn.neural_network import MLPClassifier
        return MLPClassifier(hidden_layer_sizes=(64, 32), alpha=1e-3, early_stopping=True, n_iter_no_change=10,
                             max_iter=200, random_state=seed)
    raise ValueError(name)


def available_algorithms() -> list[str]:
    algos = ["logistic", "random_forest", "hist_gb", "mlp"]
    for mod, name in (("xgboost", "xgboost"), ("lightgbm", "lightgbm")):
        try:
            __import__(mod)
            algos.append(name)
        except Exception:
            pass
    return algos


def run_seed(seed: int, algos: list[str]) -> tuple[list[dict], dict]:
    df = clean_categorical_codes(load_raw_data())
    Xtr, Xte, ytr, yte = split_train_test(df, random_state=seed)
    Xtr_fe, med = add_derived_features(Xtr)
    Xte_fe = add_derived_features(Xte, medians=med)
    num = [c for c in Xtr_fe.columns if c not in CATEGORICAL_COLS]
    pre = build_preprocessor(num)
    Xtr_p, names = fit_transform_preprocessor(pre, Xtr_fe)
    Xte_p = pre.transform(Xte_fe)
    Xtr_a, Xte_a = np.asarray(Xtr_p, float), np.asarray(Xte_p, float)
    ytr, yte = np.asarray(ytr), np.asarray(yte)
    spw = float((ytr == 0).sum() / max((ytr == 1).sum(), 1))

    pca_full = PCA(random_state=seed).fit(Xtr_a)
    cum = np.cumsum(pca_full.explained_variance_ratio_)
    spaces = {"raw": (Xtr_a, Xte_a, Xtr_a.shape[1])}
    for th in THRESHOLDS:
        k = int(np.argmax(cum >= th) + 1)
        p = PCA(n_components=k, random_state=seed).fit(Xtr_a)
        spaces[f"pca{int(th * 100)}"] = (p.transform(Xtr_a), p.transform(Xte_a), k)

    rows, probs = [], {}
    for algo in algos:
        for sp, (A, B, dims) in spaces.items():
            m = make_model(algo, seed, spw)
            t0 = time.perf_counter()
            m.fit(A, ytr)
            fit_s = time.perf_counter() - t0
            pr = m.predict_proba(B)[:, 1]
            ev = evaluate_model(yte, pr)
            rows.append({"seed": seed, "algorithm": algo, "space": sp, "dims": dims, "fit_seconds": round(fit_s, 3),
                         "AUC": ev["AUC_ROC"], "KS": ev["KS_statistic"], "PR_AUC": ev["PR_AUC"]})
            probs[(algo, sp)] = pr
    # kiểm định cặp (bootstrap) raw vs PCA ngưỡng dự án, mỗi thuật toán
    key = f"pca{int(PCA_VARIANCE_THRESHOLD * 100)}"
    boot = {algo: bootstrap_auc_diff_ci(yte, probs[(algo, "raw")], probs[(algo, key)], n_iter=300, random_state=seed)
            for algo in algos}
    return rows, boot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="*", default=STABILITY_SEEDS)
    a = ap.parse_args()
    algos = available_algorithms()
    all_rows, boots = [], {}
    for s in a.seeds:
        r, b = run_seed(s, algos)
        all_rows += r
        boots[s] = b
        print("seed", s, "xong")
    df = pd.DataFrame(all_rows)
    summ = (df.groupby(["algorithm", "space"]).agg(dims=("dims", "mean"), AUC_mean=("AUC", "mean"), AUC_std=("AUC", "std"),
            KS_mean=("KS", "mean"), PR_AUC_mean=("PR_AUC", "mean"), fit_seconds=("fit_seconds", "mean")).reset_index())
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_DIR / "results.csv", index=False)
    wins = {}
    key = f"pca{int(PCA_VARIANCE_THRESHOLD * 100)}"
    for algo in algos:
        d = df[df.algorithm == algo].pivot(index="seed", columns="space", values="AUC")
        wins[algo] = {"pca_beats_raw_seeds": int((d[key] > d["raw"]).sum()), "n_seeds": int(len(d)),
                      "mean_diff_auc": float((d[key] - d["raw"]).mean())}
    rep = {"algorithms": algos, "seeds": a.seeds, "pca_threshold_project": PCA_VARIANCE_THRESHOLD,
           "summary": summ.round(5).to_dict("records"), "pca_vs_raw": wins,
           "bootstrap_auc_diff_pca_minus_raw": {str(s): b for s, b in boots.items()}}
    (OUT_DIR / "results.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(summ.round(4).to_string(index=False))
    print(json.dumps(wins, indent=1))


if __name__ == "__main__":
    main()
