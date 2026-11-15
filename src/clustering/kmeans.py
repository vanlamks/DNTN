"""K-Means clustering + lựa chọn số cụm bằng Elbow / Silhouette."""
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from src.config import KMEANS_K_RANGE


def scan_k(X, k_range=KMEANS_K_RANGE, random_state: int = 42, sample_size: int = 5000):
    """Trả về WCSS và Silhouette score cho từng k trong k_range."""
    wcss, sil_scores = [], []
    rng = np.random.default_rng(random_state)
    for k in k_range:
        km = KMeans(n_clusters=k, random_state=random_state, n_init=10)
        labels = km.fit_predict(X)
        wcss.append(km.inertia_)
        idx = rng.choice(len(X), size=min(sample_size, len(X)), replace=False)
        sil_scores.append(silhouette_score(X[idx], labels[idx]))
    return list(k_range), wcss, sil_scores


def fit_kmeans(X_train, n_clusters: int, random_state: int) -> KMeans:
    return KMeans(n_clusters=n_clusters, random_state=random_state, n_init=10).fit(X_train)
