"""PCA — giảm chiều dữ liệu, xác định số PC theo tỉ lệ phương sai giải thích."""
import numpy as np
from sklearn.decomposition import PCA
from src.config import PCA_VARIANCE_THRESHOLD


def fit_pca_full(X_train_proc, random_state: int) -> PCA:
    """Fit PCA đầy đủ (không giới hạn n_components) để phân tích phương sai."""
    return PCA(random_state=random_state).fit(X_train_proc)


def select_n_components(pca_full: PCA, threshold: float = PCA_VARIANCE_THRESHOLD) -> int:
    cum_var = np.cumsum(pca_full.explained_variance_ratio_)
    return int(np.argmax(cum_var >= threshold) + 1)


def fit_pca(X_train_proc, n_components: int, random_state: int) -> PCA:
    return PCA(n_components=n_components, random_state=random_state).fit(X_train_proc)
