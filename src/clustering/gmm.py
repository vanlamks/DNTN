"""Gaussian Mixture Model — đối chứng với K-Means (Stage 2)."""
from sklearn.mixture import GaussianMixture


def scan_gmm_components(X, k_range, random_state: int = 42):
    """Trả về BIC, AIC cho từng số component trong k_range."""
    bics, aics = [], []
    for k in k_range:
        gmm = GaussianMixture(n_components=k, random_state=random_state).fit(X)
        bics.append(gmm.bic(X))
        aics.append(gmm.aic(X))
    return list(k_range), bics, aics


def fit_gmm(X_train, n_components: int, random_state: int) -> GaussianMixture:
    return GaussianMixture(n_components=n_components, random_state=random_state).fit(X_train)
