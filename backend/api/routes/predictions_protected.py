"""
/api/v1/predictions và /api/v1/my-predictions — luồng CHO NGƯỜI ĐÃ ĐĂNG NHẬP.

PHÂN QUYỀN & KIỂM TRA MỨC ĐỐI TƯỢNG (object-level / chống IDOR):
- GET /my-predictions      : mọi tài khoản đăng nhập. user_id lấy từ JWT, KHÔNG
                             nhận user_id từ client -> chỉ thấy lịch sử CỦA MÌNH.
- GET /predictions/{id}    : cần PREDICTION_READ + dự đoán phải là CỦA MÌNH; hoặc
                             có PREDICTION_HISTORY_READ (xem được của mọi người).
                             Không phải của mình -> 404 (không phải 403, để không
                             lộ "id này có tồn tại nhưng không phải của bạn").
- GET /predictions         : PREDICTION_HISTORY_READ (xem TẤT CẢ) — STAFF/ANALYST/ADMIN
                             theo cấu hình; USER thường KHÔNG có quyền này.
- POST /predictions        : PREDICTION_CREATE, ghi created_by = người đang đăng nhập.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.api.dependencies import audit_ctx, get_current_user, require_permission
from backend.api.schemas.customer import PredictRequest
from backend.api.schemas.prediction import PredictionResult
from backend.services.prediction_service import predict_and_save
from src.persistence import queries
from src.persistence.audit import write_audit_log
from src.persistence.rbac import has_permission


def _segment_name(segment_id):
    """Tên phân khúc (V30) từ bộ xếp nhóm đang nạp; None nếu dự đoán cũ (segment -1) hoặc chưa có bộ xếp nhóm."""
    if segment_id is None or segment_id < 0:
        return None
    from backend.services.model_loader import registry
    for p in (getattr(registry, "segmenter", None) or {}).get("profiles", []):
        if p["id"] == segment_id:
            return p["name"]
    return None

router = APIRouter(prefix="/api/v1", tags=["Prediction (Protected)"])


@router.post("/predictions", response_model=PredictionResult)
def predict_authenticated(request_body: PredictRequest, request: Request,
                          user=Depends(require_permission("PREDICTION_CREATE"))):
    try:
        return predict_and_save(request_body, created_by=user.id, ctx=audit_ctx(request),
                                overwrite_customer=has_permission(user.id, "CUSTOMER_UPDATE"))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/my-predictions")
def my_predictions(request: Request, limit: int = Query(50, ge=1, le=200), user=Depends(get_current_user)):
    """Lịch sử dự đoán CỦA CHÍNH MÌNH — không cần permission đặc biệt, chỉ cần đăng nhập."""
    write_audit_log(action="VIEW_OWN_PREDICTIONS", resource="predictions", user_id=user.id,
                     success=True, **audit_ctx(request))
    return queries.predictions_of_user(user.id, limit)


@router.get("/predictions", dependencies=[Depends(require_permission("PREDICTION_HISTORY_READ"))])
def list_all_predictions(request: Request, limit: int = Query(50, ge=1, le=500),
                         user=Depends(get_current_user)):
    write_audit_log(action="VIEW_ALL_PREDICTIONS", resource="predictions", user_id=user.id,
                     success=True, **audit_ctx(request))
    return queries.recent_predictions(limit, include_owner=True)


@router.get("/predictions/{prediction_id}")
def get_prediction(prediction_id: int, request: Request,
                   user=Depends(require_permission("PREDICTION_READ"))):
    can_see_all = has_permission(user.id, "PREDICTION_HISTORY_READ")
    belongs = queries.prediction_belongs_to_user(prediction_id, user.id)

    if belongs is None or not (belongs or can_see_all):
        # Cùng 404 cho cả "không tồn tại" lẫn "không phải của bạn" — chống dò id.
        write_audit_log(action="DENIED_VIEW_PREDICTION", resource="predictions",
                         resource_id=str(prediction_id), user_id=user.id, success=False, **audit_ctx(request))
        raise HTTPException(status_code=404, detail="Không tìm thấy dự đoán")

    write_audit_log(action="VIEW_PREDICTION", resource="predictions", resource_id=str(prediction_id),
                     user_id=user.id, success=True, **audit_ctx(request))
    return queries.get_prediction(prediction_id)


@router.get("/my-predictions/{prediction_id}")
def own_prediction_detail(prediction_id: int, request: Request, user=Depends(get_current_user)):
    """Kết quả đầy đủ của MỘT dự đoán thuộc về chính mình (PD, điểm, mức rủi ro, PD1/PD2/PD cuối, khả năng chi trả).

    Khả năng chi trả được tính lại từ phần mở rộng đã lưu (applicant_context) nên luôn khớp quy tắc hiện hành.
    Không phải của mình hoặc không tồn tại -> cùng 404 (chống dò id).
    """
    if queries.prediction_belongs_to_user(prediction_id, user.id) is not True:
        write_audit_log(action="DENIED_VIEW_PREDICTION", resource="predictions", resource_id=str(prediction_id),
                        user_id=user.id, success=False, **audit_ctx(request))
        raise HTTPException(status_code=404, detail="Không tìm thấy dự đoán")
    from src.persistence.db import session_scope
    from src.persistence.schema import Prediction
    with session_scope() as db:
        row = db.get(Prediction, prediction_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dự đoán")
        out = {
            "prediction_id": row.id, "saved": True,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "probability_default": row.probability_default, "probability_default_uci": row.pd_calibrated,
            "credit_score": row.credit_score, "segment": row.segment, "segment_name": _segment_name(row.segment),
            "risk_level": {"level": row.risk_level, "label": row.risk_label},
            "algorithm": row.algorithm, "model_strategy": row.model_strategy,
            "ensemble": row.ensemble, "affordability": None,
            "input_summary": {k: (row.input_data or {}).get(k) for k in ("LIMIT_BAL", "AGE")},
        }
        context = dict(row.applicant_context) if row.applicant_context else None
    if context:
        try:
            from backend.api.schemas.customer import ApplicantContext
            from backend.services.affordability import assess_affordability, combine_with_model
            from src.scoring.credit_score import pd_to_risk_level
            aff = assess_affordability(ApplicantContext(**context))
            aff["combined"] = combine_with_model(pd_to_risk_level(out["probability_default"]), aff)
            out["affordability"] = aff
        except Exception:
            out["affordability"] = None   # chỉ số phụ: lỗi không làm mất kết quả chính
    write_audit_log("VIEW_OWN_PREDICTION", "predictions", resource_id=str(prediction_id), user_id=user.id, **audit_ctx(request))
    return out


@router.get("/my-predictions/{prediction_id}/reasons")
def own_prediction_reasons(prediction_id: int, request: Request, user=Depends(get_current_user)):
    """Small, non-numeric SHAP explanation only for the prediction's real owner.

    No raw SHAP magnitudes/feature values; no explanations for another user's IDs.
    """
    if queries.prediction_belongs_to_user(prediction_id, user.id) is not True:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự đoán")
    from src.persistence.db import session_scope
    from src.persistence.schema import Prediction
    from backend.services.inference_service import explain_customer
    from backend.api.schemas.customer import CustomerInput
    with session_scope() as db:
        row = db.get(Prediction, prediction_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dự đoán")
        financial = dict(row.input_data)
    try:
        explanation = explain_customer(CustomerInput(**financial))
    except Exception:
        raise HTTPException(status_code=503, detail="Chưa thể tạo giải thích cho dự đoán này")
    from backend.services.reason_advice import build_reasons
    risk_up, risk_down = build_reasons(explanation.shap_values)
    reasons = risk_up + risk_down   # giữ khoá cũ để tương thích; giao diện dùng risk_up / risk_down
    write_audit_log("VIEW_OWN_REASONS", "predictions", resource_id=str(prediction_id),
                    user_id=user.id, **audit_ctx(request))
    return {"prediction_id":prediction_id,"reasons":reasons,"risk_up":risk_up,"risk_down":risk_down,
            "note":"SHAP chỉ diễn giải mô hình tại hồ sơ; không phải nguyên nhân thực hay tỷ lệ đóng góp đảm bảo. Không chứa biến bổ sung chưa huấn luyện."}
