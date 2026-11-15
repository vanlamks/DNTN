"""Dự đoán + lưu kết quả vào PostgreSQL (predictions, liên kết customers) + audit."""
import logging

from backend.api.schemas.customer import PredictRequest
from backend.api.schemas.prediction import PredictionResult
from backend.config import SAVE_PREDICTIONS
from backend.services.inference_service import predict_customer
from backend.services.model_loader import registry
from src.persistence.audit import write_audit_log

logger = logging.getLogger(__name__)


def predict_and_save(
    request: PredictRequest, created_by: int | None = None, ctx: dict | None = None,
    overwrite_customer: bool = False,
) -> PredictionResult:
    """
    Luồng: dự đoán -> lưu Customer + Prediction -> ghi audit -> trả kết quả.

    Luôn trả về kết quả dự báo. Nếu lưu DB thất bại (DB tắt, sai mật khẩu...) thì chỉ
    ghi cảnh báo và trả saved=False — không làm hỏng chức năng dự báo chính.

    created_by: id user đang đăng nhập nếu gọi qua route protected, None nếu
    gọi qua route public (ẩn danh). KHÁC với customer_id (xem schema.Prediction).

    overwrite_customer: True CHỈ khi người gọi là nhân viên có quyền CUSTOMER_UPDATE —
    lúc đó mới được sửa dữ liệu hồ sơ khách hàng đã có. Công khai/USER thường: chỉ điền
    chỗ trống, không ghi đè (xem customers.find_or_create_customer_ex).

    ctx: {"ip_address", "request_id", "endpoint", "http_method"} để ghi audit.
    """
    ctx = ctx or {}
    result = predict_customer(request.financial)
    if request.applicant_context is not None:
        try:
            from backend.services.affordability import assess_affordability
            result.affordability = assess_affordability(request.applicant_context)
            from backend.services.affordability import combine_with_model
            result.affordability["combined"] = combine_with_model(result.risk_level.model_dump(), result.affordability)
            from backend.services.model2_service import combine_pd
            ens = combine_pd(result.probability_default, result.affordability, request.applicant_context)
            result.ensemble = ens
            if ens["used"]:
                # PD cuối trở thành kết quả chính (điểm, mức rủi ro, lưu DB); PD model 1 giữ trong ensemble["pd1"]
                from src.scoring.credit_score import pd_to_risk_level, pd_to_score
                from backend.api.schemas.prediction import RiskLevel
                lv = pd_to_risk_level(ens["pd_final"])
                result.probability_default = ens["pd_final"]
                result.credit_score = round(pd_to_score(ens["pd_final"]), 1)
                result.risk_level = RiskLevel(**lv)
                result.affordability["combined"] = combine_with_model(lv, result.affordability)
        except Exception:  # chỉ số phụ: lỗi ở đây không được làm hỏng dự đoán chính
            logger.exception("Không tính được chỉ số khả năng chi trả")
    audit_ok = True
    customer_id = None

    if SAVE_PREDICTIONS:
        try:
            from src.persistence.auth import create_claim_token
            from src.persistence.customers import find_or_create_customer_ex
            from src.persistence.writer import save_prediction

            customer_id, customer_created = find_or_create_customer_ex(
                request.identity or {}, overwrite=overwrite_customer,
                owner_user_id=(created_by if (created_by and not overwrite_customer) else None))
            result.prediction_id = save_prediction(
                request.financial.model_dump(), result.model_dump(),
                customer_id=customer_id, created_by=created_by,
                pipeline_run_id=registry.pipeline_run_id, model_version=registry.model_version,
                applicant_context=request.applicant_context.model_dump(exclude_none=True) if request.applicant_context else None,
                ensemble=result.ensemble,
            )
            result.saved = True

            # Claim token cấp cho MỌI dự đoán công khai đã lưu (kể cả không điền định danh) để
            # khách có thể "Tạo tài khoản để lưu và tra cứu lịch sử". Token gắn với ĐÚNG dự
            # đoán này, nên chỉ nhận được dự đoán của chính mình — không nhận vơ được hồ sơ
            # hay lịch sử của ai khác dù gõ trùng SĐT. Người đã đăng nhập (created_by có giá
            # trị) không cần token: dự đoán đã thuộc về họ rồi.
            if created_by is None:
                result.claim_token = create_claim_token(
                    result.prediction_id, customer_id, fresh=customer_created)
        except Exception as e:
            audit_ok = False
            logger.warning("Không lưu được dự đoán vào PostgreSQL: %s", e)

    write_audit_log(
        action="PREDICTION_CREATED", resource="predictions",
        resource_id=str(result.prediction_id) if result.prediction_id else None,
        user_id=created_by, success=audit_ok and (result.saved or not SAVE_PREDICTIONS),
        ip_address=ctx.get("ip_address"), request_id=ctx.get("request_id"),
        endpoint=ctx.get("endpoint"), http_method=ctx.get("http_method"),
        # KHÔNG ghi input_data (23 trường tài chính) hay định danh vào audit —
        # chỉ ghi metadata tối thiểu đủ để truy vết, tránh nhân bản PII.
        extra_data={"anonymous": created_by is None, "has_customer": customer_id is not None,
                    "risk_level": result.risk_level.level},
    )
    return result
