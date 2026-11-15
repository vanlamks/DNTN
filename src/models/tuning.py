"""
Tối ưu hyperparameter cho Model 3 (segment có cỡ mẫu nhỏ) bằng RandomizedSearchCV.
Xem Pipeline_v2, mục 4.3.
"""
from sklearn.model_selection import RandomizedSearchCV

DEFAULT_PARAM_GRIDS = {
    "random_forest": {
        "max_depth": [4, 6, 8],
        "min_samples_leaf": [10, 20, 40],
        "n_estimators": [200, 300, 500],
    },
    "xgboost": {
        "max_depth": [3, 4, 5],
        "learning_rate": [0.03, 0.05, 0.08, 0.1],
        "n_estimators": [200, 300, 500],
    },
}


def tune_model(model, X, y, algorithm: str, n_iter: int = 20, cv: int = 3, random_state: int = 42):
    param_grid = DEFAULT_PARAM_GRIDS.get(algorithm)
    if param_grid is None:
        model.fit(X, y)
        return model
    search = RandomizedSearchCV(
        model, param_distributions=param_grid, n_iter=n_iter, cv=cv,
        scoring="roc_auc", random_state=random_state, n_jobs=-1,
    )
    search.fit(X, y)
    return search.best_estimator_
