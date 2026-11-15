"""
Quét số cụm k = 2..8 trong không gian PCA để có CĂN CỨ chọn k (thay vì đặt cố định N_CLUSTERS = 3).

Vì sao cần quét: một con số k không có căn cứ là câu hỏi hội đồng chắc chắn hỏi. Không có một chỉ số nào quyết định k,
nên script đo 5 góc nhìn rồi để người đọc cân nhắc:
  1. Silhouette (cao tốt)                      - cụm tách rõ, gọn
  2. Davies-Bouldin (thấp tốt)                  - cụm cách xa nhau so với độ rộng
  3. Calinski-Harabasz (cao tốt)                - tỷ số phương sai giữa cụm/trong cụm (thường tăng theo k)
  4. Độ ổn định: ARI trung bình giữa các seed   - cụm có lặp lại khi khởi tạo khác không
  5. Giá trị nghiệp vụ: eta^2 của nhãn vỡ nợ     - tỷ lệ biến thiên vỡ nợ mà cụm giải thích được; quy mô cụm nhỏ nhất
     (đo bằng NHÃN, chỉ để đánh giá sau, KHÔNG dùng để phân cụm)
Chạy:  python scripts/cluster_k_sweep.py     ->  outputs/segmentation/k_sweep.json, k_sweep.csv, k_sweep.png
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score  # noqa: E402

from src.clustering.pca import fit_pca, fit_pca_full, select_n_components  # noqa: E402
from src.config import CATEGORICAL_COLS, OUTPUTS_DIR  # noqa: E402
from src.data.cleaning import clean_categorical_codes  # noqa: E402
from src.data.load_data import load_raw_data  # noqa: E402
from src.data.split import split_train_test  # noqa: E402
from src.features.feature_engineering import add_derived_features  # noqa: E402
from src.features.preprocessing import build_preprocessor, fit_transform_preprocessor  # noqa: E402

KS = list(range(2, 9))
SEEDS = [42, 7, 123, 2024, 99]
SIL_SAMPLE = 10000


def eta_squared(labels: np.ndarray, y: np.ndarray) -> float:
    """Tỷ lệ phương sai của nhãn vỡ nợ được giải thích bởi cụm (0..1)."""
    tot = ((y - y.mean()) ** 2).sum()
    between = sum((labels == c).sum() * (y[labels == c].mean() - y.mean()) ** 2 for c in np.unique(labels))
    return float(between / tot) if tot > 0 else 0.0


def main() -> None:
    df = clean_categorical_codes(load_raw_data())
    X_train, _, y_train, _ = split_train_test(df, random_state=42)
    X_fe, _ = add_derived_features(X_train)
    num_cols = [c for c in X_fe.columns if c not in CATEGORICAL_COLS]
    X_proc, _names = fit_transform_preprocessor(build_preprocessor(num_cols), X_fe)
    y = y_train.reset_index(drop=True).to_numpy().astype(float)
    pca = fit_pca(X_proc, n_components=select_n_components(fit_pca_full(X_proc, random_state=42)), random_state=42)
    Z = pca.transform(X_proc)

    rows = []
    for k in KS:
        labs = [KMeans(n_clusters=k, random_state=s, n_init=10).fit(Z) for s in SEEDS]
        ref = labs[0]
        l0 = ref.labels_
        sizes = np.bincount(l0, minlength=k) / len(l0)
        rates = np.array([y[l0 == c].mean() for c in range(k)])
        ari = [adjusted_rand_score(a.labels_, b.labels_) for a, b in combinations(labs, 2)]
        rows.append({
            "k": k,
            "inertia": float(ref.inertia_),
            "silhouette": float(silhouette_score(Z, l0, sample_size=SIL_SAMPLE, random_state=42)),
            "davies_bouldin": float(davies_bouldin_score(Z, l0)),
            "calinski_harabasz": float(calinski_harabasz_score(Z, l0)),
            "stability_ari_mean": float(np.mean(ari)), "stability_ari_min": float(np.min(ari)),
            "eta2_default": eta_squared(l0, y),
            "default_rate_range": float(rates.max() - rates.min()),
            "min_cluster_share": float(sizes.min()),
        })
        print(f"k={k}: sil={rows[-1]['silhouette']:.4f} db={rows[-1]['davies_bouldin']:.3f} "
              f"ari={rows[-1]['stability_ari_mean']:.3f} eta2={rows[-1]['eta2_default']:.4f} min={sizes.min():.3f}", flush=True)

    out_dir = OUTPUTS_DIR / "segmentation"
    out_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out_dir / "k_sweep.csv", index=False)
    (out_dir / "k_sweep.json").write_text(json.dumps({
        "meta": {"n_train": int(len(Z)), "n_components": int(Z.shape[1]), "seeds": SEEDS, "space": "PCA",
                 "note": "eta2 và tỷ lệ vỡ nợ dùng nhãn chỉ để đánh giá, không tham gia phân cụm."},
        "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 4, figsize=(15, 3.4))
        for a, key, ttl in zip(ax, ["silhouette", "davies_bouldin", "stability_ari_mean", "eta2_default"],
                               ["Silhouette (cao tốt)", "Davies-Bouldin (thấp tốt)", "Ổn định ARI (cao tốt)", "eta² vỡ nợ (cao tốt)"]):
            a.plot(KS, [r[key] for r in rows], marker="o")
            a.set_title(ttl, fontsize=10)
            a.set_xlabel("k")
        fig.tight_layout()
        fig.savefig(out_dir / "k_sweep.png", dpi=150)
    except Exception as e:  # noqa: BLE001
        print("Không vẽ được biểu đồ:", e)


if __name__ == "__main__":
    main()
