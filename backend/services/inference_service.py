"""
Lớp cầu nối duy nhất giữa API routes và các model artifact.
Routes KHÔNG được gọi trực tiếp joblib / model — luôn đi qua đây, để khi đổi
Model 1/2/3 hoặc đổi thuật toán chính, chỉ cần sửa file này.
"""
import pandas as pd

from backend.services.model_loader import registry
from backend.config import ACTIVE_ALGORITHM, ACTIVE_MODEL_STRATEGY
from backend.api.schemas.customer import CustomerInput
from backend.api.schemas.prediction import PredictionResult, RiskLevel, ShapExplanation

from src.scoring.credit_score import pd_to_score, pd_to_risk_level, adjust_pd
from src.explainability.shap_analysis import explain_single_customer
from src.features.feature_engineering import add_derived_features


def _preprocess(customer: CustomerInput) -> pd.DataFrame:
    """
    CustomerInput -> DataFrame -> add_derived_features() (DÙNG CHUNG với lúc train,
    medians lấy từ feature_medians.joblib đã fit trên train) -> preprocessor.transform().

    QUAN TRỌNG: đây là ĐÚNG một hàm add_derived_features() dùng cho cả train, test
    và inference — không viết bản feature engineering riêng ở backend.
    """
    raw_df = pd.DataFrame([customer.model_dump()])
    raw_df_fe = add_derived_features(raw_df, medians=registry.feature_medians)
    if registry.v4_active:
        raw_df_fe = raw_df_fe[registry.feature_columns]
    X_proc = registry.preprocessor.transform(raw_df_fe)
    feature_names = registry.preprocessor.get_feature_names_out()
    return pd.DataFrame(X_proc, columns=feature_names)


def _assign_segment(X_proc) -> dict:
    """Xếp khách vào phân khúc (V30). Không có bộ xếp nhóm hoặc lỗi thì trả segment = -1, không làm hỏng dự đoán."""
    seg = getattr(registry, "segmenter", None)
    if seg is None:
        return {"segment": -1}
    try:
        from src.clustering.serving import assign_segments, segment_info
        sid = int(assign_segments(seg, X_proc)[0])
        info = segment_info(seg, sid) or {}
        return {"segment": sid, "segment_name": info.get("name"), "segment_default_rate": info.get("default_rate"),
                "segment_share": info.get("share")}
    except Exception:  # noqa: BLE001
        return {"segment": -1}


def predict_customer(customer: CustomerInput) -> PredictionResult:
    if not registry.loaded:
        raise RuntimeError(
            "Model chưa được load. Hãy chạy `python main.py` để huấn luyện và lưu "
            "artifact vào models/ trước, sau đó khởi động lại backend."
        )

    X_proc = _preprocess(customer)
    if registry.v4_active:
        raw_pd = float(registry.prediction_models.predict_proba(X_proc)[:, 1][0])
        pd_uci = float(registry.calibrator.predict([raw_pd])[0])
        pd_value = float(adjust_pd(pd_uci))   # V19: hiệu chỉnh mặt bằng; PD gốc giữ ở probability_default_uci
        return PredictionResult(
            probability_default_uci=round(pd_uci, 4),
            probability_default=round(pd_value, 4), credit_score=round(pd_to_score(pd_value), 1),
            risk_level=RiskLevel(**pd_to_risk_level(pd_value)), **_assign_segment(X_proc),
            algorithm=registry.model_metadata["algorithm"], model_strategy="model1_baseline"
        )
    X_pca = registry.pca.transform(X_proc)
    segment = int(registry.clustering.predict(X_pca)[0])

    if ACTIVE_MODEL_STRATEGY == "segmented":
        model = registry.prediction_models[segment]
    else:
        model = registry.prediction_models

    pd_value = float(model.predict_proba(X_proc)[:, 1][0])
    score = pd_to_score(pd_value)
    risk = pd_to_risk_level(pd_value)

    return PredictionResult(
        probability_default=round(pd_value, 4),
        credit_score=round(score, 1),
        segment=segment,
        risk_level=RiskLevel(**risk),
        algorithm=ACTIVE_ALGORITHM,
        model_strategy=ACTIVE_MODEL_STRATEGY,
    )


def explain_customer(customer: CustomerInput) -> ShapExplanation:
    X_proc = _preprocess(customer)
    if registry.v4_active:
        basic = explain_single_customer(registry.prediction_models, X_proc)
        # Phần mở rộng: nhóm yếu tố + so với dữ liệu + what-if (None nếu thiếu dữ liệu tham chiếu).
        from backend.services.explain_service import build_explanation
        extra = build_explanation(customer, X_proc, registry.prediction_models) or {}
        return ShapExplanation(**basic, **extra)
    X_pca = registry.pca.transform(X_proc)
    segment = int(registry.clustering.predict(X_pca)[0])
    model = (registry.prediction_models[segment]
             if ACTIVE_MODEL_STRATEGY == "segmented" else registry.prediction_models)

    result = explain_single_customer(model, X_proc)
    return ShapExplanation(**result)
