"""Độ đo đánh giá chất lượng phân cụm: Silhouette, Davies-Bouldin."""
from sklearn.metrics import silhouette_score, davies_bouldin_score


def evaluate_clustering(X, labels) -> dict:
    return {
        "silhouette": silhouette_score(X, labels),
        "davies_bouldin": davies_bouldin_score(X, labels),
    }
