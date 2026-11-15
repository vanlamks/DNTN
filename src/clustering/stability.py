"""
Độ ổn định CỤM (nội tại, 1 seed) bằng bootstrap resampling + Adjusted Rand Index (ARI).
LƯU Ý: khác với src/validation/multiseed.py (đo ổn định KẾT LUẬN qua nhiều seed khác nhau).
"""
import numpy as np
from sklearn.metrics import adjusted_rand_score
from src.config import CLUSTER_BOOTSTRAP_ITER


def bootstrap_cluster_ari(X, cluster_fn, n_iter: int = CLUSTER_BOOTSTRAP_ITER, random_state: int = 42):
    """
    cluster_fn: callable(X_subset, random_state) -> labels
    Trả về danh sách ARI giữa mỗi lần bootstrap và lần gán nhãn gốc (labels đầy đủ).
    """
    rng = np.random.default_rng(random_state)
    base_labels = cluster_fn(X, random_state)

    ari_scores = []
    n = len(X)
    for i in range(n_iter):
        idx = rng.choice(n, size=n, replace=True)
        boot_labels = cluster_fn(X[idx], random_state + i + 1)
        ari_scores.append(adjusted_rand_score(base_labels[idx], boot_labels))
    return ari_scores
