"""
So sánh K-Means với Gaussian Mixture Model (GMM) trong không gian PCA, cùng k = 4 (theo đề cương: GMM làm đối chứng).

Đo trên TẬP TRAIN (fit) và TẬP TEST (gán nhãn mới, không fit lại):
  - Silhouette, Davies-Bouldin, Calinski-Harabasz (chất lượng cụm trong không gian PCA)
  - Độ ổn định: ARI trung bình giữa các seed khởi tạo
  - Giá trị nghiệp vụ: eta^2 của nhãn vỡ nợ, tỷ lệ vỡ nợ từng cụm, quy mô cụm nhỏ nhất (nhãn chỉ dùng để đánh giá sau)
Chạy:  python scripts/gmm_vs_kmeans.py   ->  outputs/segmentation/gmm_vs_kmeans.json
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score  # noqa: E402
from sklearn.mixture import GaussianMixture  # noqa: E402

from src.clustering.pca import fit_pca, fit_pca_full, select_n_components  # noqa: E402
from src.config import CATEGORICAL_COLS, OUTPUTS_DIR  # noqa: E402
from src.data.cleaning import clean_categorical_codes  # noqa: E402
from src.data.load_data import load_raw_data  # noqa: E402
from src.data.split import split_train_test  # noqa: E402
from src.features.feature_engineering import add_derived_features  # noqa: E402
from src.features.preprocessing import build_preprocessor, fit_transform_preprocessor  # noqa: E402

K = 4
SEEDS = [42, 7, 123, 2024, 99]


def eta2(lab, y):
    tot = ((y - y.mean()) ** 2).sum()
    return float(sum((lab == c).sum() * (y[lab == c].mean() - y.mean()) ** 2 for c in np.unique(lab)) / tot)


def quality(Z, lab, y, rng):
    idx = rng.choice(len(Z), size=min(10000, len(Z)), replace=False)
    sizes = np.bincount(lab, minlength=K)
    rates = [float(y[lab == c].mean()) if (lab == c).any() else float("nan") for c in range(K)]
    return {"silhouette": float(silhouette_score(Z[idx], lab[idx])), "davies_bouldin": float(davies_bouldin_score(Z, lab)),
            "calinski_harabasz": float(calinski_harabasz_score(Z, lab)), "eta2_default": eta2(lab, y),
            "min_cluster_share": float(sizes.min() / len(lab)), "cluster_shares": [round(float(s / len(lab)), 4) for s in sizes],
            "default_rate_by_cluster": [round(r, 4) for r in rates],
            "default_rate_range": float(np.nanmax(rates) - np.nanmin(rates))}


def main():
    df = clean_categorical_codes(load_raw_data())
    Xtr, Xte, ytr, yte = split_train_test(df, random_state=42)
    Xtr_fe, med = add_derived_features(Xtr)
    Xte_fe = add_derived_features(Xte, medians=med)
    num = [c for c in Xtr_fe.columns if c not in CATEGORICAL_COLS]
    pre = build_preprocessor(num)
    Xp, _ = fit_transform_preprocessor(pre, Xtr_fe)
    Xtp = pre.transform(Xte_fe)
    pca = fit_pca(Xp, n_components=select_n_components(fit_pca_full(Xp, random_state=42)), random_state=42)
    Z, Zt = pca.transform(Xp), pca.transform(Xtp)
    y, yt = np.asarray(ytr, float), np.asarray(yte, float)
    rng = np.random.default_rng(42)
    out = {"k": K, "n_components_pca": int(Z.shape[1]), "n_train": int(len(Z)), "n_test": int(len(Zt)), "methods": {}}
    for name in ("kmeans", "gmm_full", "gmm_diag"):
        fits, labs, labt = [], [], []
        for s in SEEDS:
            if name == "kmeans":
                m = KMeans(n_clusters=K, n_init=10, random_state=s).fit(Z)
            else:
                m = GaussianMixture(n_components=K, covariance_type=name.split("_")[1], n_init=3, reg_covar=1e-4, random_state=s).fit(Z)
            fits.append(m); labs.append(m.predict(Z)); labt.append(m.predict(Zt))
        ari = [adjusted_rand_score(a, b) for a, b in combinations(labs, 2)]
        out["methods"][name] = {"train": quality(Z, labs[0], y, rng), "test": quality(Zt, labt[0], yt, rng),
                                "stability_ari_mean": float(np.mean(ari)), "stability_ari_min": float(np.min(ari))}
        print(name, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in out["methods"][name]["train"].items() if k in ("silhouette", "davies_bouldin", "eta2_default", "min_cluster_share")}), "ARI", round(float(np.mean(ari)), 3), flush=True)
    p = OUTPUTS_DIR / "segmentation" / "gmm_vs_kmeans.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", p)


if __name__ == "__main__":
    main()
