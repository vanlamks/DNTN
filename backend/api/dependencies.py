"""
Dependency FastAPI cho xác thực (authentication) và phân quyền (authorization).

NGUYÊN TẮC: mọi kiểm tra quyền PHẢI nằm ở đây, chạy ở SERVER cho từng request —
không bao giờ tin tưởng việc frontend ẩn nút/route. Đây chính là lớp
"Request -> JWT -> User -> Role -> Permission -> Data access -> Response"
trong tài liệu RBAC đã thống nhất.
"""
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.persistence.audit import write_audit_log
from src.persistence.auth import decode_access_token
from src.persistence.rbac import get_user_by_id, has_permission

_bearer_scheme = HTTPBearer(auto_error=False)


def _client_ip(request: Request) -> str | None:
    # Never trust X-Forwarded-For from untrusted clients. Reverse proxy must log real IP.
    return request.client.host if request.client else None


def audit_ctx(request: Request) -> dict:
    """
    Ngữ cảnh request để ghi vào audit_logs (mục 9 — request tracing): IP,
    request_id (sinh ở middleware, xem backend/main.py), endpoint, HTTP method.
    Dùng: write_audit_log(..., **audit_ctx(request))
    """
    return {
        "ip_address": _client_ip(request),
        "request_id": getattr(request.state, "request_id", None),
        "endpoint": request.url.path,
        "http_method": request.method,
    }


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
):
    """
    401 nếu chưa đăng nhập / token sai / token hết hạn / user không còn ACTIVE.
    Trả về đối tượng User (đã expunge khỏi session, dùng được sau khi trả về).
    """
    if credentials is None:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập (thiếu Bearer token)")

    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(status_code=401, detail="Token không hợp lệ hoặc đã hết hạn")

    user = get_user_by_id(int(payload["sub"]))
    if user is None:
        raise HTTPException(status_code=401, detail="Tài khoản không tồn tại")
    if user.status != "ACTIVE":
        raise HTTPException(status_code=401, detail=f"Tài khoản đang ở trạng thái {user.status}, chưa thể đăng nhập")

    request.state.current_user = user
    request.state.client_ip = _client_ip(request)
    return user


async def get_optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
):
    """
    Cho endpoint CÔNG KHAI nhưng muốn biết ai đang gọi nếu đã đăng nhập (vd. /predict).
    - Không gửi token  -> None (khách vãng lai, vẫn dùng được bình thường).
    - Có token nhưng sai/hết hạn/tài khoản bị khoá -> 401 (KHÔNG âm thầm coi là ẩn danh:
      nếu không, người dùng tưởng đang đăng nhập mà kết quả không vào lịch sử của họ,
      và frontend không biết để đăng xuất phiên đã chết).
    """
    if credentials is None:
        return None
    return await get_current_user(request, credentials)


def require_permission(permission_code: str):
    """
    Factory tạo dependency kiểm tra 1 permission cụ thể. Dùng trong route:
        @router.get("/x", dependencies=[Depends(require_permission("CUSTOMER_READ"))])
    403 nếu đã đăng nhập nhưng không đủ quyền (401 đã được get_current_user xử lý
    cho trường hợp chưa đăng nhập). Mọi lần bị từ chối đều ghi audit log.
    """
    async def checker(request: Request, user=Depends(get_current_user)):
        if not has_permission(user.id, permission_code):
            write_audit_log(
                action=f"DENIED_{permission_code}", resource=permission_code.split("_")[0].lower(),
                user_id=user.id, success=False, **audit_ctx(request),
            )
            raise HTTPException(status_code=403, detail=f"Không đủ quyền: cần {permission_code}")
        return user
    return checker
