"""
Stage 1 — Thí nghiệm đối chứng: phân cụm trên RAW SPACE (đã chuẩn hoá, chưa giảm
chiều) so với PCA SPACE (đã giảm chiều), tại cùng k=4.
Quy tắc quyết định: 2 chỉ số đồng thuận -> chọn không gian đó; mâu thuẫn -> ưu tiên
Silhouette (xem Pipeline_v2, mục 2.3).
"""
import pandas as pd
from src.clustering.kmeans import fit_kmeans
from src.clustering.evaluation import evaluate_clustering
from src.config import N_CLUSTERS


def compare_raw_vs_pca(X_train_proc, X_train_pca, random_state: int) -> pd.DataFrame:
    km_raw = fit_kmeans(X_train_proc, N_CLUSTERS, random_state)
    km_pca = fit_kmeans(X_train_pca, N_CLUSTERS, random_state)

    metrics_raw = evaluate_clustering(X_train_proc, km_raw.labels_)
    metrics_pca = evaluate_clustering(X_train_pca, km_pca.labels_)

    return pd.DataFrame({"Raw space": metrics_raw, "PCA space": metrics_pca}).T
