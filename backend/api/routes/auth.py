"""
/api/v1/auth/* — register/login. KHÔNG cần đăng nhập để gọi (ngược lại mới đúng).

LUỒNG ĐĂNG KÝ (theo thiết kế mới):
  Dự đoán xong -> server trả kèm claim_token -> khách bấm "Tạo tài khoản" ->
  POST /register {username, email, password, claim_token}
  -> tài khoản ACTIVE ngay + role USER -> hồ sơ Customer được gắn vào tài khoản
  -> đăng nhập xem lịch sử của CHÍNH MÌNH qua GET /api/v1/my-predictions.
"""
import logging
import os
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.api.dependencies import audit_ctx, get_current_user
from backend.api.schemas.auth import (ChangePasswordRequest, ForgotPasswordRequest, LoginRequest, RegisterRequest,
                                      RegisterResponse, ResetPasswordRequest, TokenResponse, UserOut)
from backend.core.rate_limit import rate_limit
from src.persistence.audit import write_audit_log
from src.persistence.auth import (create_access_token, create_reset_token, decode_claim_token, decode_reset_token,
                                  hash_password, reset_token_matches, verify_password)
from src.persistence.customers import link_customer_to_user
from src.persistence.reset_requests import create_request
from src.persistence.mailer import mail_configured, send_mail
from src.persistence.writer import claim_prediction
from src.persistence.rbac import (create_active_user, get_user_by_id, get_user_by_username_or_email,
                                  get_user_by_login_identifier, get_user_permissions, get_user_roles, set_user_password)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post("/register", response_model=RegisterResponse,
             dependencies=[Depends(rate_limit("register", 5, 600))])  # 5 lần / 10 phút / IP
def register(body: RegisterRequest, request: Request):
    existing = get_user_by_username_or_email(body.username) or get_user_by_username_or_email(body.email)
    if existing is not None:
        raise HTTPException(status_code=409, detail="Username hoặc email đã được sử dụng")

    # KHÔNG cho phép tự chọn role ở đây — đăng ký tự phục vụ luôn là USER.
    # STAFF/ANALYST chỉ Admin gán được qua POST /users/{id}/roles/{role_code}.
    user_id = create_active_user(body.username, body.email, hash_password(body.password), role_code="USER")

    prediction_claimed = False
    customer_linked = False
    claim = decode_claim_token(body.claim_token) if body.claim_token else None
    if claim is not None:
        prediction_claimed = claim_prediction(claim["prediction_id"], user_id)
        # Chỉ liên kết hồ sơ khách hàng khi (a) nhận dự đoán thành công VÀ (b) hồ sơ do chính
        # lần dự đoán đó TẠO MỚI. Hồ sơ có sẵn (khớp theo SĐT/email gõ vào) là của người khác
        # — không được gắn vào tài khoản này.
        if prediction_claimed and claim["fresh"] and claim["customer_id"] is not None:
            customer_linked = link_customer_to_user(claim["customer_id"], user_id)

    write_audit_log(
        action="REGISTER", resource="users", resource_id=str(user_id), user_id=user_id, success=True,
        extra_data={"prediction_claimed": prediction_claimed, "customer_linked": customer_linked,
                    "claim_token_provided": bool(body.claim_token)},
        **audit_ctx(request),
    )
    return RegisterResponse(id=user_id, username=body.username, status="ACTIVE",
                            prediction_claimed=prediction_claimed, customer_linked=customer_linked)


@router.post("/login", response_model=TokenResponse,
             dependencies=[Depends(rate_limit("login", 10, 300))])  # 10 lần / 5 phút / IP — chống dò mật khẩu
def login(body: LoginRequest, request: Request):
    user = get_user_by_login_identifier(body.identifier)   # username/email/SĐT/Gmail của hồ sơ

    if user is None or not verify_password(body.password, user.password_hash):
        write_audit_log(action="LOGIN_FAILED", resource="users", user_id=user.id if user else None,
                         success=False, **audit_ctx(request))
        raise HTTPException(status_code=401, detail="Sai tài khoản (username/email/SĐT) hoặc mật khẩu")

    if user.status != "ACTIVE":
        write_audit_log(action="LOGIN_BLOCKED", resource="users", user_id=user.id,
                         success=False, extra_data={"status": user.status}, **audit_ctx(request))
        raise HTTPException(status_code=401, detail=f"Tài khoản đang ở trạng thái {user.status}, chưa thể đăng nhập")

    token = create_access_token(user.id, user.username)
    write_audit_log(action="LOGIN", resource="users", user_id=user.id, success=True, **audit_ctx(request))

    return TokenResponse(
        access_token=token,
        user=UserOut(id=user.id, username=user.username, email=user.email, status=user.status,
                     roles=get_user_roles(user.id), permissions=sorted(get_user_permissions(user.id))),
    )


FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
GENERIC_FORGOT = ("Nếu tài khoản tồn tại: có email thì chúng tôi đã gửi hướng dẫn đặt lại mật khẩu (kiểm tra cả thư rác); "
                  "chưa có email thì yêu cầu đã được chuyển cho quản trị viên, người này sẽ liên hệ lại qua số điện thoại bạn đã đăng ký.")


@router.post("/forgot-password", dependencies=[Depends(rate_limit("forgot", 5, 600))])  # 5 lần / 10 phút / IP
def forgot_password(body: ForgotPasswordRequest, request: Request):
    """Gửi liên kết đặt lại mật khẩu tới email của tài khoản. LUÔN trả cùng một thông báo để không lộ tài khoản nào tồn tại."""
    ident = body.identifier.strip()
    user = get_user_by_login_identifier(ident)
    sent = False
    if user is not None and user.status == "ACTIVE" and user.email:
        token = create_reset_token(user.id, user.password_hash)
        link = f"{FRONTEND_URL}/reset-password?token={token}"
        sent = send_mail(
            user.email, "Đặt lại mật khẩu – Credit Risk PCA",
            f"Xin chào {user.username},\n\nBạn (hoặc ai đó) đã yêu cầu đặt lại mật khẩu. Bấm vào liên kết dưới đây "
            f"(có hiệu lực 15 phút, chỉ dùng một lần):\n{link}\n\nNếu không phải bạn yêu cầu, hãy bỏ qua thư này; "
            f"mật khẩu hiện tại vẫn an toàn.")
    queued = False
    if user is not None and user.status == "ACTIVE" and not sent:   # không có email, hoặc gửi thư thất bại → ADMIN xử lý
        create_request(user.id)
        queued = True
    write_audit_log(action="PASSWORD_RESET_REQUESTED", resource="users",
                    resource_id=str(user.id) if user else None, user_id=user.id if user else None, success=True,
                    extra_data={"mail_sent": sent, "status": "queued" if queued else "none", "smtp_configured": mail_configured(), "found": user is not None},
                    **audit_ctx(request))
    return {"message": GENERIC_FORGOT}


@router.post("/reset-password", dependencies=[Depends(rate_limit("reset", 10, 600))])
def reset_password(body: ResetPasswordRequest, request: Request):
    data = decode_reset_token(body.token)
    user = get_user_by_id(data["user_id"]) if data else None
    # Token sai/hết hạn/đã dùng (mật khẩu đã đổi nên dấu vân tay không còn khớp) đều trả cùng một lỗi.
    if user is None or user.status != "ACTIVE" or not reset_token_matches(data["pf"], user.password_hash):
        write_audit_log(action="PASSWORD_RESET_FAILED", resource="users", success=False, **audit_ctx(request))
        raise HTTPException(status_code=400, detail="Liên kết không hợp lệ hoặc đã hết hạn. Hãy yêu cầu đặt lại mật khẩu lần nữa.")
    set_user_password(user.id, hash_password(body.new_password))
    write_audit_log(action="PASSWORD_RESET_DONE", resource="users", resource_id=str(user.id), user_id=user.id,
                    success=True, **audit_ctx(request))
    return {"message": "Đã đặt lại mật khẩu. Bạn có thể đăng nhập bằng mật khẩu mới."}


@router.post("/change-password", dependencies=[Depends(rate_limit("changepw", 10, 600))])
def change_password(body: ChangePasswordRequest, request: Request, current=Depends(get_current_user)):
    user = get_user_by_id(current.id)
    if user is None or not verify_password(body.current_password, user.password_hash):
        write_audit_log(action="PASSWORD_CHANGE_FAILED", resource="users", user_id=current.id, success=False, **audit_ctx(request))
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng")
    if body.new_password == body.current_password:
        raise HTTPException(status_code=400, detail="Mật khẩu mới phải khác mật khẩu hiện tại")
    set_user_password(user.id, hash_password(body.new_password))
    write_audit_log(action="PASSWORD_CHANGED", resource="users", resource_id=str(user.id), user_id=user.id,
                    success=True, **audit_ctx(request))
    return {"message": "Đã đổi mật khẩu."}
