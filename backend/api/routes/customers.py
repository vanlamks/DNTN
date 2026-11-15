"""
API cho thông tin khách hàng (bảng customers):
- GET /schema  : metadata các trường để FRONTEND TỰ VẼ FORM (tên, nhãn 3 ngôn
  ngữ, có tra cứu được không). Thêm cột mới vào Customer (schema.py) là endpoint
  này tự trả thêm trường mới, không cần sửa route này hay sửa frontend.
- GET /lookup  : tìm khách hàng cũ theo đúng 1 định danh tra-cứu-được, kèm dữ
  liệu tài chính (23 trường) của lần dự đoán gần nhất để frontend điền sẵn form.
"""
from fastapi import APIRouter, HTTPException, Query, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
import logging
from backend.api.dependencies import require_permission, get_current_user
from src.persistence.rbac import get_user_roles
from backend.core.rate_limit import rate_limit

from src.persistence.db import is_db_configured

router = APIRouter(prefix="/api/v1/customers", tags=["Customers"])


def _require_db():
    if not is_db_configured():
        raise HTTPException(status_code=503, detail="Chưa cấu hình DATABASE_URL trong .env")


@router.get("/schema")
def customer_schema():
    _require_db()
    from src.persistence.customers import get_customer_field_schema
    return {"fields": get_customer_field_schema()}


@router.get("/lookup", dependencies=[Depends(require_permission("CUSTOMER_READ")), Depends(rate_limit("customer_lookup", 10, 60))])
def lookup_customer(
    field: str = Query(..., description="Tên cột tra cứu, vd. phone/email/national_id"),
    value: str = Query(..., min_length=1),
    user=Depends(get_current_user),
):
    if not ({"STAFF", "ADMIN"} & set(get_user_roles(user.id))):
        raise HTTPException(status_code=403, detail="Tra cứu định danh chỉ dành cho STAFF/ADMIN")
    _require_db()
    from src.persistence.customers import find_customer
    try:
        result = find_customer(field, value)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logging.getLogger(__name__).exception("Customer lookup failure")
        raise HTTPException(status_code=503, detail="Dịch vụ dữ liệu tạm thời không khả dụng")

    if result is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng")
    return result

class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: str | None = Field(None, max_length=150)
    address: str | None = Field(None, max_length=255)
    phone: str | None = Field(None, max_length=20)
    email: str | None = Field(None, max_length=120)


@router.get("/me")
def my_profile(user=Depends(get_current_user)):
    """Hồ sơ khách hàng gắn với tài khoản đang đăng nhập (để form tự nhớ SĐT/Gmail). Chỉ trả hồ sơ CỦA CHÍNH MÌNH."""
    _require_db()
    from src.persistence.customers import get_customer_by_user_id
    return {"customer": get_customer_by_user_id(user.id)}


@router.put("/me", dependencies=[Depends(rate_limit("profile_update", 10, 60))])
def update_my_profile(body: ProfileUpdate, request: Request, user=Depends(get_current_user)):
    """
    Bổ sung thông tin vào CHÍNH hồ sơ của mình: chỉ điền ô trống (vd. đã có SĐT, giờ thêm Gmail vẫn là cùng một khách hàng,
    không tạo hồ sơ mới). Giá trị đã có không bị ghi đè; SĐT/Gmail đang thuộc hồ sơ khác bị từ chối.
    """
    _require_db()
    from backend.api.dependencies import audit_ctx
    from src.persistence.audit import write_audit_log
    from src.persistence.customers import update_own_profile
    try:
        out = update_own_profile(user.id, body.model_dump(exclude_none=True))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    write_audit_log("UPDATE_OWN_PROFILE", "customers", resource_id=str((out["customer"] or {}).get("id")), user_id=user.id,
                    extra_data={"filled": out["filled"], "skipped": [x["field"] for x in out["skipped"]]}, **audit_ctx(request))
    return out
