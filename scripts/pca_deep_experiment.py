"""
PCA ĐI SÂU cho bài toán dự báo vỡ nợ (UCI Taiwan). Trả lời: PCA có giúp không, giúp ở đâu, vì sao.

  A. Đường cong AUC theo SỐ THÀNH PHẦN (so với không PCA)
  B. PCA THEO KHỐI biến (chỉ nén hóa đơn / hóa đơn + số tiền trả), giữ nguyên các biến còn lại
  C. GHÉP đặc trưng gốc + điểm PCA (không thay thế)
  D. Giảm chiều CÓ GIÁM SÁT (PLS) so với PCA không giám sát
  E. Phương sai ≠ sức dự báo: AUC đơn biến của từng thành phần chính + tải lên biến gốc
  F. Độ ổn định của thành phần chính theo seed (độ tương đồng không gian con)

PCA/PLS chỉ fit trên TRAIN. Thuật toán: logistic, hist_gb và xgboost (nếu đã cài).
Chạy:  python scripts/pca_deep_experiment.py [--seeds 42 7 123] [--quick]
Kết quả: outputs/pca_deep/results.json, results.csv và các biểu đồ .png (nếu có matplotlib).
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
from sklearn.cross_decomposition import PLSRegression  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from scripts.pca_prediction_experiment import available_algorithms, make_model  # noqa: E402
from src.config import CATEGORICAL_COLS, OUTPUTS_DIR  # noqa: E402
from src.data.cleaning import clean_categorical_codes  # noqa: E402
from src.data.load_data import load_raw_data  # noqa: E402
from src.data.split import split_train_test  # noqa: E402
from src.features.feature_engineering import add_derived_features  # noqa: E402
from src.features.preprocessing import build_preprocessor, fit_transform_preprocessor  # noqa: E402
from src.validation.metrics import evaluate_model  # noqa: E402

OUT = OUTPUTS_DIR / "pca_deep"
K_GRID = [2, 4, 6, 8, 10, 12, 15, 17, 20, 25, 30, 35, 40]


def prep(seed):
    df = clean_categorical_codes(load_raw_data())
    Xtr, Xte, ytr, yte = split_train_test(df, random_state=seed)
    Xtr_fe, med = add_derived_features(Xtr)
    Xte_fe = add_derived_features(Xte, medians=med)
    num = [c for c in Xtr_fe.columns if c not in CATEGORICAL_COLS]
    pre = build_preprocessor(num)
    Xtr_p, names = fit_transform_preprocessor(pre, Xtr_fe)
    A, B = np.asarray(Xtr_p, float), np.asarray(pre.transform(Xte_fe), float)
    return A, B, np.asarray(ytr), np.asarray(yte), [str(n).split("__", 1)[-1] for n in names]


def fit_eval(algo, seed, A, B, ytr, yte):
    spw = float((ytr == 0).sum() / max((ytr == 1).sum(), 1))
    m = make_model(algo, seed, spw).fit(A, ytr)
    ev = evaluate_model(yte, m.predict_proba(B)[:, 1])
    return ev["AUC_ROC"], ev["KS_statistic"]


def pca_block(A, B, cols, th=0.90, seed=0):
    """Nén chỉ các cột `cols` bằng PCA (giữ >= th phương sai), các cột còn lại giữ nguyên."""
    rest = [i for i in range(A.shape[1]) if i not in cols]
    full = PCA(random_state=seed).fit(A[:, cols])
    k = int(np.argmax(np.cumsum(full.explained_variance_ratio_) >= th) + 1)
    p = PCA(n_components=k, random_state=seed).fit(A[:, cols])
    return (np.hstack([A[:, rest], p.transform(A[:, cols])]), np.hstack([B[:, rest], p.transform(B[:, cols])]), k)


def subspace_similarity(U, V):
    """Trung bình cos^2 góc chính giữa hai không gian con (1 = trùng hoàn toàn)."""
    s = np.linalg.svd(U @ V.T, compute_uv=False)
    return float(np.mean(s ** 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="*", default=[42, 7, 123])
    ap.add_argument("--quick", action="store_true", help="chỉ 1 seed, lưới k thưa")
    a = ap.parse_args()
    seeds = a.seeds[:1] if a.quick else a.seeds
    grid = [2, 6, 12, 17, 30] if a.quick else K_GRID
    algos = available_algorithms()
    rows, comp_rows, loadings, comps_by_seed = [], [], None, {}

    for seed in seeds:
        A, B, ytr, yte, names = prep(seed)
        idx = {n: i for i, n in enumerate(names)}
        bill = [i for n, i in idx.items() if n.startswith("BILL_AMT")]
        payamt = [i for n, i in idx.items() if n.startswith("PAY_AMT")]
        full = PCA(random_state=seed).fit(A)
        ev_ratio = full.explained_variance_ratio_

        def add(algo, family, variant, dims, auc, ks):
            rows.append({"seed": seed, "algorithm": algo, "family": family, "variant": variant, "dims": int(dims),
                         "AUC": auc, "KS": ks})

        for algo in algos:
            auc, ks = fit_eval(algo, seed, A, B, ytr, yte); add(algo, "baseline", "raw", A.shape[1], auc, ks)
            # A. đường cong theo số thành phần
            for k in grid:
                p = PCA(n_components=k, random_state=seed).fit(A)
                auc, ks = fit_eval(algo, seed, p.transform(A), p.transform(B), ytr, yte); add(algo, "A_k_curve", f"pca_k{k}", k, auc, ks)
            # B. PCA theo khối
            for name, cols in (("pca_bill", bill), ("pca_bill_payamt", bill + payamt)):
                As, Bs, k = pca_block(A, B, cols, seed=seed)
                auc, ks = fit_eval(algo, seed, As, Bs, ytr, yte); add(algo, "B_block", name, As.shape[1], auc, ks)
            # C. ghép gốc + điểm PCA
            for k in (5, 10):
                p = PCA(n_components=k, random_state=seed).fit(A)
                auc, ks = fit_eval(algo, seed, np.hstack([A, p.transform(A)]), np.hstack([B, p.transform(B)]), ytr, yte)
                add(algo, "C_augment", f"raw+pca{k}", A.shape[1] + k, auc, ks)
            # D. PLS (có giám sát)
            for k in (5, 10, 17):
                pls = PLSRegression(n_components=k, scale=False).fit(A, ytr)
                auc, ks = fit_eval(algo, seed, pls.transform(A), pls.transform(B), ytr, yte); add(algo, "D_pls", f"pls_k{k}", k, auc, ks)
        print("seed", seed, "xong A-D")

        # E. phương sai vs sức dự báo (từng thành phần, trên TEST, không rò rỉ vì PCA fit trên train)
        Zte = full.transform(B)
        for j in range(min(20, Zte.shape[1])):
            auc = roc_auc_score(yte, Zte[:, j])
            comp_rows.append({"seed": seed, "pc": j + 1, "variance_ratio": float(ev_ratio[j]),
                              "auc_univariate": float(max(auc, 1 - auc))})
        if loadings is None:
            loadings = []
            for j in range(6):
                top = np.argsort(-np.abs(full.components_[j]))[:6]
                loadings.append({"pc": j + 1, "variance_ratio": float(ev_ratio[j]),
                                 "top": [{"feature": names[t], "weight": round(float(full.components_[j][t]), 3)} for t in top]})
        comps_by_seed[seed] = full.components_[:17]

    # F. độ ổn định không gian con 17 chiều giữa các seed (mỗi seed là một split khác)
    ks_ = list(comps_by_seed)
    stab = [{"seed_a": ks_[i], "seed_b": ks_[j], "subspace_similarity_17": subspace_similarity(comps_by_seed[ks_[i]], comps_by_seed[ks_[j]])}
            for i in range(len(ks_)) for j in range(i + 1, len(ks_))]

    df = pd.DataFrame(rows)
    cdf = pd.DataFrame(comp_rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "results.csv", index=False)
    summ = (df.groupby(["algorithm", "family", "variant"]).agg(dims=("dims", "mean"), AUC=("AUC", "mean"), AUC_std=("AUC", "std"),
            KS=("KS", "mean")).reset_index())
    base = summ[summ.variant == "raw"].set_index("algorithm")["AUC"]
    summ["delta_vs_raw"] = summ.apply(lambda r: r["AUC"] - base[r["algorithm"]], axis=1)
    comp_sum = cdf.groupby("pc").agg(variance_ratio=("variance_ratio", "mean"), auc_univariate=("auc_univariate", "mean")).reset_index()
    corr = float(np.corrcoef(comp_sum["variance_ratio"], comp_sum["auc_univariate"] - 0.5)[0, 1])
    report = {
        "algorithms": algos, "seeds": seeds, "summary": summ.round(5).to_dict("records"),
        "components": comp_sum.round(5).to_dict("records"), "variance_vs_predictive_corr": corr,
        "loadings": loadings, "stability": stab,
        "best_by_algorithm": {al: summ[summ.algorithm == al].sort_values("AUC", ascending=False).head(3)[["variant", "AUC"]].round(4).to_dict("records") for al in algos},
    }
    (OUT / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 4.2))
        for al in algos:
            c = summ[(summ.algorithm == al) & (summ.family == "A_k_curve")].sort_values("dims")
            ax.plot(c["dims"], c["AUC"], marker="o", label=f"{al} + PCA")
            ax.axhline(base[al], ls="--", lw=1, color=ax.lines[-1].get_color(), label=f"{al} không PCA")
        ax.set_xlabel("Số thành phần chính"); ax.set_ylabel("AUC (test)"); ax.legend(fontsize=8); ax.grid(alpha=.3)
        fig.tight_layout(); fig.savefig(OUT / "auc_vs_components.png", dpi=160); plt.close(fig)
        fig, ax = plt.subplots(figsize=(7, 4.2))
        ax.bar(comp_sum["pc"] - 0.2, comp_sum["variance_ratio"] / comp_sum["variance_ratio"].max(), 0.4, label="Phương sai (chuẩn hóa)")
        ax.bar(comp_sum["pc"] + 0.2, (comp_sum["auc_univariate"] - 0.5) / (comp_sum["auc_univariate"] - 0.5).max(), 0.4, label="Sức dự báo đơn biến (AUC−0.5, chuẩn hóa)")
        ax.set_xlabel("Thành phần chính"); ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(OUT / "variance_vs_predictive.png", dpi=160); plt.close(fig)
    except Exception as e:  # không có matplotlib vẫn có JSON/CSV
        print("Bỏ qua biểu đồ:", e)

    print(summ.round(4).to_string(index=False))
    print("tương quan phương sai vs sức dự báo của thành phần:", round(corr, 3))
    print("ổn định không gian con:", stab)


if __name__ == "__main__":
    main()
