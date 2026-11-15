"""SHAP (TreeExplainer) — giải thích mô hình cho baseline và từng phân khúc."""
import numpy as np
import pandas as pd
import shap


def compute_shap_values(model, X_sample: pd.DataFrame):
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_sample)
    return explainer, shap_values


def shap_importance_table(shap_values, feature_names) -> pd.DataFrame:
    return pd.DataFrame({
        "feature": feature_names,
        "mean_abs_shap": np.abs(shap_values).mean(axis=0),
    }).sort_values("mean_abs_shap", ascending=False)


def explain_single_customer(model, X_row: pd.DataFrame) -> dict:
    """
    Trả về SHAP values cho 1 khách hàng — dùng cho SHAP waterfall ở Stage 5 / frontend.
    X_row: DataFrame 1 dòng, đã qua đúng pipeline preprocessor -> (PCA nếu áp dụng).
    """
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_row)
    base_value = explainer.expected_value
    if isinstance(base_value, (list, np.ndarray)):
        base_value = base_value[-1] if hasattr(base_value, "__len__") else base_value
    return {
        "base_value": float(base_value),
        "shap_values": dict(zip(X_row.columns, np.ravel(shap_values))),
    }
