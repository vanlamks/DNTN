"""
Giải thích nâng cao cho model v4: SHAP gộp theo nhóm yếu tố, đối chiếu với dữ liệu tham
chiếu (phân vị, mức ảnh hưởng so với điển hình) và phân tích what-if (counterfactual).

Lớp này chỉ ĐIỀU PHỐI — toàn bộ phép tính nằm ở src/explainability/factor_analysis.py và
counterfactual.py (hàm thuần, có kiểm thử). Dữ liệu tham chiếu nằm ở
models/v4/explain_reference.json (dựng bằng scripts/build_explain_reference.py, được kiểm
SHA-256 khi khởi động nếu có trong manifest).

Nếu thiếu file tham chiếu, hàm trả về None và inference_service quay về SHAP cơ bản.
"""
from __future__ import annotations

import logging
import re

import numpy as np
import pandas as pd

from backend.api.schemas.customer import CustomerInput
from backend.services.model_loader import registry
from src.explainability.counterfactual import RAW_INPUTS, run_counterfactual
from src.explainability.factor_analysis import pd_percentile, summarize_shap
from src.explainability.shap_analysis import explain_single_customer
from src.features.feature_engineering import add_derived_features
from src.scoring.credit_score import pd_to_risk_level, adjust_pd

logger = logging.getLogger(__name__)

NOTES = [
    "SHAP tính theo log-odds của XGBoost, không phải điểm phần trăm xác suất.",
    "Nhóm yếu tố = tổng SHAP của các đặc trưng cùng bản chất (vd. PAY_1..PAY_6, DELAY_MONTHS, "
    "MAX_DELAY đều là 'trễ hạn'), nên yếu tố chủ chốt không bị chẻ nhỏ.",
    "Phân vị và 'gấp mấy lần điển hình' so với dữ liệu UCI 2005 (Đài Loan), không phải dân số Việt Nam.",
    "What-if là phân tích độ nhạy của model, không phải lời khuyên tín dụng hay quan hệ nhân quả; "
    "lịch sử đã xảy ra không thể đổi.",
]

_PREFIX = re.compile(r"^(num__|cat__)")


def _strip(name: str) -> str:
    return _PREFIX.sub("", name)


def _calibrated_pd(df_raw: pd.DataFrame) -> np.ndarray:
    """Dữ liệu thô (đủ 19 đầu vào) -> PD ĐÃ hiệu chỉnh, đúng pipeline suy luận."""
    fe = add_derived_features(df_raw, medians=registry.feature_medians)[registry.feature_columns]
    X = registry.preprocessor.transform(fe)
    names = registry.preprocessor.get_feature_names_out()
    X_df = pd.DataFrame(X, columns=names)
    raw = registry.prediction_models.predict_proba(X_df)[:, 1]
    return np.asarray(adjust_pd(np.asarray(registry.calibrator.predict(raw), dtype=float)), dtype=float)


def _reference_frame(ref: dict) -> pd.DataFrame:
    return pd.DataFrame(ref["reference_rows"])[RAW_INPUTS].astype(float)


def _global_importance(ref: dict) -> dict[str, float]:
    """mean|SHAP| từng đặc trưng trên mẫu tham chiếu (tính 1 lần, nhớ trong registry)."""
    cache = registry._explain_cache
    if "global_importance" in cache:
        return cache["global_importance"]
    import shap  # nạp muộn: chỉ cần khi thực sự giải thích

    df = _reference_frame(ref)
    fe = add_derived_features(df, medians=registry.feature_medians)[registry.feature_columns]
    names = registry.preprocessor.get_feature_names_out()
    X_df = pd.DataFrame(registry.preprocessor.transform(fe), columns=names)
    values = shap.TreeExplainer(registry.prediction_models).shap_values(X_df)
    imp = np.abs(np.asarray(values)).mean(axis=0)
    cache["global_importance"] = {_strip(n): float(v) for n, v in zip(names, imp)}
    return cache["global_importance"]


def _reference_pds(ref: dict) -> np.ndarray:
    cache = registry._explain_cache
    if "reference_pds" not in cache:
        cache["reference_pds"] = _calibrated_pd(_reference_frame(ref))
    return cache["reference_pds"]


def build_explanation(customer: CustomerInput, X_proc: pd.DataFrame, model) -> dict | None:
    """
    Trả về dict các trường MỞ RỘNG của ShapExplanation, hoặc None nếu chưa có dữ liệu tham
    chiếu / lỗi (không bao giờ làm hỏng phần SHAP cơ bản).
    """
    ref = registry.explain_reference
    if not ref or not registry.v4_active:
        return None
    try:
        base = explain_single_customer(model, X_proc)
        shap_clean = {_strip(k): float(v) for k, v in base["shap_values"].items()}

        raw_df = pd.DataFrame([customer.model_dump()])
        fe_row = add_derived_features(raw_df, medians=registry.feature_medians)[registry.feature_columns].iloc[0]
        values = {c: float(fe_row[c]) for c in registry.feature_columns}

        groups, features = summarize_shap(
            shap_clean, ref["groups"], feature_values=values,
            global_importance=_global_importance(ref), grids=ref.get("feature_grids"),
        )

        pd_now = float(_calibrated_pd(raw_df)[0])
        what_if = run_counterfactual(
            customer.model_dump(), _calibrated_pd, pd_to_risk_level, ref,
        )
        return {
            "probability_default": round(pd_now, 4),
            "risk_level": pd_to_risk_level(pd_now),
            "pd_percentile": pd_percentile(pd_now, _reference_pds(ref)),
            "reference": {"default_rate": ref.get("default_rate"), "n_rows": ref.get("n_rows")},
            "groups": groups,
            "features": features,
            "what_if": what_if,
            "notes": NOTES,
        }
    except Exception:  # giải thích nâng cao là phần thêm — lỗi ở đây không được chặn SHAP cơ bản
        logger.exception("Không dựng được giải thích nâng cao; trả SHAP cơ bản")
        return None

