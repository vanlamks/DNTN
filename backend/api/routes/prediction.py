"""
LUỒNG CÔNG KHAI (không bắt buộc đăng nhập): nhập thông tin -> chống spam -> dự đoán ->
lưu Customer + Prediction -> trả kết quả (kèm claim_token nếu chưa đăng nhập, để mời
"Tạo tài khoản để lưu và tra cứu lịch sử").

- Chưa đăng nhập: dự đoán ẩn danh (created_by NULL), chỉ ĐIỀN chỗ trống của hồ sơ khách hàng.
- Đã đăng nhập (gửi Bearer token): dự đoán được ghi created_by = chính họ, nên xuất hiện
  trong GET /my-predictions. Chỉ nhân viên có CUSTOMER_UPDATE mới sửa được hồ sơ có sẵn.

Endpoint này CHỈ ghi và trả kết quả của chính request đó — không có cách nào đọc lại dữ
liệu khách hàng/người dùng/audit khác qua đây.
"""
from fastapi import APIRouter, Depends, HTTPException, Request

from backend.api.dependencies import audit_ctx, get_optional_user
from backend.api.schemas.customer import PredictRequest
from backend.api.schemas.prediction import PredictionResult
from backend.core.rate_limit import rate_limit
from backend.services.prediction_service import predict_and_save
from src.persistence.rbac import has_permission

router = APIRouter(prefix="/api/v1/predict", tags=["Prediction (Public)"])


@router.post("", response_model=PredictionResult,
             dependencies=[Depends(rate_limit("predict", 20, 60))])  # 20 lần / phút / IP — chống spam
def predict(request_body: PredictRequest, request: Request, user=Depends(get_optional_user)):
    created_by = user.id if user else None
    can_update = bool(user) and has_permission(user.id, "CUSTOMER_UPDATE")
    try:
        return predict_and_save(request_body, created_by=created_by, ctx=audit_ctx(request),
                                overwrite_customer=can_update)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
