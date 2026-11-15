"""
ĐÁNH GIÁ CHẶT: repeated stratified CV + kiểm định thống kê + chi phí + hiệu chỉnh + phân tích lỗi.

  1. So sánh KHÔNG PCA vs PCA(90%) bằng repeated CV (PCA/tiền xử lý fit TRONG từng fold, không rò rỉ):
     chênh lệch AUC theo fold, kiểm định t hiệu chỉnh Nadeau-Bengio (có tính tương quan giữa các fold) và Wilcoxon.
  2. Chi phí quyết định: chọn ngưỡng tối thiểu hóa chi phí (bỏ sót vỡ nợ đắt hơn từ chối nhầm) trên dự đoán out-of-fold,
     với nhiều tỷ lệ chi phí FN:FP. Tỷ lệ chi phí là GIẢ ĐỊNH nghiệp vụ, không đo từ dữ liệu.
  3. Hiệu chỉnh: Brier, ECE; và ảnh hưởng của điều chỉnh mặt bằng PD (src.scoring.credit_score.adjust_pd).
  4. Phân tích lỗi theo nhóm (trễ hạn PAY_1, hạn mức, tuổi) trên dự đoán out-of-fold.

Chạy:  python scripts/rigorous_evaluation.py [--repeats 3] [--folds 5] [--quick]
Thuật toán: logistic, hist_gb và xgboost nếu đã cài. Kết quả: outputs/rigorous/results.json + results.csv.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import brier_score_loss, roc_auc_score  # noqa: E402
from sklearn.model_selection import RepeatedStratifiedKFold  # noqa: E402

from src.config import CATEGORICAL_COLS, OUTPUTS_DIR, PCA_VARIANCE_THRESHOLD, TARGET_COL  # noqa: E402
from src.data.cleaning import clean_categorical_codes  # noqa: E402
from src.data.load_data import load_raw_data  # noqa: E402
from src.features.feature_engineering import add_derived_features  # noqa: E402
from src.features.preprocessing import build_preprocessor, fit_transform_preprocessor  # noqa: E402
from src.scoring.credit_score import adjust_pd  # noqa: E402
from src.validation.calibration import expected_calibration_error  # noqa: E402

OUT = OUTPUTS_DIR / "rigorous"
COST_RATIOS = [2, 3, 5, 10]   # chi phí bỏ sót 1 người vỡ nợ / chi phí từ chối nhầm 1 người tốt


def make(algo, seed):
    if algo == "logistic":
        return LogisticRegression(max_iter=2000, random_state=seed)
    if algo == "hist_gb":
        return HistGradientBoostingClassifier(max_depth=4, learning_rate=0.06, max_iter=250, l2_regularization=1.0, random_state=seed)
    if algo == "xgboost":
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=250, max_depth=4, learning_rate=0.06, subsample=0.8, colsample_bytree=0.8,
                             eval_metric="logloss", random_state=seed, n_jobs=-1)
    raise ValueError(algo)


def algos():
    out = ["logistic", "hist_gb"]
    try:
        import xgboost  # noqa: F401
        out.append("xgboost")
    except Exception:
        pass
    return out


def nadeau_bengio(diffs, n_train, n_test):
    """t hiệu chỉnh cho repeated CV: phương sai nhân (1/k + n_test/n_train) thay vì 1/k."""
    d = np.asarray(diffs, float)
    k = len(d)
    var = d.var(ddof=1)
    if var == 0:
        return 0.0, 1.0
    t = d.mean() / np.sqrt((1 / k + n_test / n_train) * var)
    return float(t), float(2 * stats.t.sf(abs(t), k - 1))


def best_cost(y, p, ratio):
    """Ngưỡng tối thiểu hóa chi phí = ratio*FN + FP, trả (ngưỡng, chi phí/khách, recall, precision, tỷ lệ bị từ chối)."""
    order = np.argsort(-p)
    ys = y[order]
    n_pos, n = ys.sum(), len(ys)
    tp = np.cumsum(ys)
    k = np.arange(1, n + 1)
    fp = k - tp
    fn = n_pos - tp
    cost = (ratio * fn + fp) / n
    i = int(np.argmin(cost))
    # so với: chấp nhận tất cả (reject 0) và từ chối tất cả
    return float(p[order][i]), float(cost[i]), float(tp[i] / n_pos), float(tp[i] / (i + 1)), float((i + 1) / n), float(ratio * n_pos / n), float((n - n_pos) / n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    reps, folds = (1, 3) if a.quick else (a.repeats, a.folds)
    df = clean_categorical_codes(load_raw_data())
    X = df.drop(columns=[TARGET_COL]).reset_index(drop=True)
    y = df[TARGET_COL].astype(int).to_numpy()
    al = algos()
    cv = RepeatedStratifiedKFold(n_splits=folds, n_repeats=reps, random_state=42)

    rows, oof = [], {(al_, sp): np.zeros((reps, len(y))) for al_ in al for sp in ("raw", "pca")}
    for n, (tr, te) in enumerate(cv.split(X, y)):
        rep = n // folds
        Xtr_fe, med = add_derived_features(X.iloc[tr])
        Xte_fe = add_derived_features(X.iloc[te], medians=med)
        num = [c for c in Xtr_fe.columns if c not in CATEGORICAL_COLS]
        pre = build_preprocessor(num)
        Atr, _ = fit_transform_preprocessor(pre, Xtr_fe)
        Atr, Ate = np.asarray(Atr, float), np.asarray(pre.transform(Xte_fe), float)
        full = PCA(random_state=0).fit(Atr)
        k = int(np.argmax(np.cumsum(full.explained_variance_ratio_) >= PCA_VARIANCE_THRESHOLD) + 1)
        p = PCA(n_components=k, random_state=0).fit(Atr)
        spaces = {"raw": (Atr, Ate), "pca": (p.transform(Atr), p.transform(Ate))}
        for algo in al:
            for sp, (A, B) in spaces.items():
                pr = make(algo, n).fit(A, y[tr]).predict_proba(B)[:, 1]
                oof[(algo, sp)][rep, te] = pr
                rows.append({"fold": n, "repeat": rep, "algorithm": algo, "space": sp, "dims": A.shape[1],
                             "AUC": roc_auc_score(y[te], pr), "Brier": brier_score_loss(y[te], pr)})
        print("fold", n + 1, "/", reps * folds, flush=True)

    res = pd.DataFrame(rows)
    n_tr, n_te = len(y) * (folds - 1) // folds, len(y) // folds
    stat = {}
    for algo in al:
        d = res[res.algorithm == algo].pivot(index="fold", columns="space", values="AUC")
        diffs = (d["pca"] - d["raw"]).to_numpy()
        t, pval = nadeau_bengio(diffs, n_tr, n_te)
        try:
            w = float(stats.wilcoxon(diffs).pvalue)
        except ValueError:
            w = 1.0
        stat[algo] = {"auc_raw": float(d["raw"].mean()), "auc_pca": float(d["pca"].mean()), "mean_diff": float(diffs.mean()),
                      "ci95_diff_normal": [float(diffs.mean() - 1.96 * diffs.std(ddof=1) / np.sqrt(len(diffs))), float(diffs.mean() + 1.96 * diffs.std(ddof=1) / np.sqrt(len(diffs)))],
                      "t_nadeau_bengio": t, "p_nadeau_bengio": pval, "p_wilcoxon": w, "pca_wins_folds": int((diffs > 0).sum()), "n_folds": len(diffs)}

    cost, calib, errors = {}, {}, {}
    rate = float(y.mean())
    for algo in al:
        for sp in ("raw", "pca"):
            pall = oof[(algo, sp)].mean(axis=0)   # trung bình các lần lặp (mỗi mẫu được dự đoán 1 lần mỗi lần lặp)
            cost[f"{algo}/{sp}"] = {}
            for r in COST_RATIOS:
                th, c, rec, prec, rej, c_accept_all, c_reject_all = best_cost(y, pall, r)
                cost[f"{algo}/{sp}"][str(r)] = {"threshold": th, "cost_per_customer": c, "recall": rec, "precision": prec,
                                                 "reject_share": rej, "cost_accept_all": c_accept_all, "cost_reject_all": c_reject_all}
            adj = adjust_pd(pall)
            calib[f"{algo}/{sp}"] = {
                "brier": float(brier_score_loss(y, pall)), "ece": expected_calibration_error(y, pall),
                "mean_pd": float(pall.mean()), "observed_rate": rate,
                "ece_after_pd_adjustment": expected_calibration_error(y, adj), "mean_pd_after_adjustment": float(np.mean(adj))}
    # phân tích lỗi (mô hình tốt nhất không PCA)
    best = max(al, key=lambda a_: stat[a_]["auc_raw"])
    pbest = oof[(best, "raw")].mean(axis=0)
    r5 = cost[f"{best}/raw"]["5"]
    th = r5["threshold"]
    groups = {"PAY_1": X["PAY_1"].clip(-1, 3).astype(int).astype(str), "LIMIT_BAL (tứ phân vị)": pd.qcut(X["LIMIT_BAL"], 4, duplicates="drop").astype(str),
              "AGE": pd.cut(X["AGE"], [0, 25, 35, 45, 55, 100]).astype(str)}
    for gname, g in groups.items():
        out = []
        for lv in sorted(g.unique()):
            m = (g == lv).to_numpy()
            if m.sum() < 50:
                continue
            pos = y[m] == 1
            out.append({"group": lv, "n": int(m.sum()), "observed_default": float(y[m].mean()), "mean_pd": float(pbest[m].mean()),
                        "auc": float(roc_auc_score(y[m], pbest[m])) if 0 < pos.sum() < m.sum() else None,
                        "miss_rate_at_cost5": float(((pbest[m] < th) & pos).sum() / max(pos.sum(), 1)),
                        "false_reject_rate_at_cost5": float(((pbest[m] >= th) & ~pos).sum() / max((~pos).sum(), 1))})
        errors[gname] = out

    rep_ = {"algorithms": al, "repeats": reps, "folds": folds, "n_rows": int(len(y)), "pca_variance": PCA_VARIANCE_THRESHOLD,
            "statistics": stat, "cost": cost, "calibration": calib, "error_analysis": {"model": f"{best}/raw", "threshold_cost5": th, "groups": errors},
            "cost_ratio_note": "Tỷ lệ chi phí FN:FP là giả định nghiệp vụ, không đo từ dữ liệu."}
    OUT.mkdir(parents=True, exist_ok=True)
    res.to_csv(OUT / "results.csv", index=False)
    (OUT / "results.json").write_text(json.dumps(rep_, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: {m: round(v, 4) if isinstance(v, float) else v for m, v in s.items() if m != "ci95_diff_normal"} for k, s in stat.items()}, indent=1))


if __name__ == "__main__":
    main()
