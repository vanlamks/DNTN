"""Hàng đợi yêu cầu đặt lại mật khẩu cho ADMIN (khách không có email / gửi thư thất bại)."""
from datetime import datetime, timezone

from sqlalchemy import select

from src.persistence.db import session_scope
from src.persistence.schema import Customer, PasswordResetRequest, User


def _phone_of(s, user_id: int) -> str | None:
    return s.scalars(select(Customer.phone).where(Customer.user_id == user_id, Customer.phone.is_not(None))).first()


def create_request(user_id: int) -> int:
    """Tạo yêu cầu PENDING; nếu tài khoản đã có một yêu cầu đang chờ thì dùng lại (không nhân bản)."""
    with session_scope() as s:
        old = s.scalars(select(PasswordResetRequest).where(
            PasswordResetRequest.user_id == user_id, PasswordResetRequest.status == "PENDING")).first()
        if old is not None:
            return old.id
        r = PasswordResetRequest(user_id=user_id, contact_phone=_phone_of(s, user_id))
        s.add(r)
        s.flush()
        return r.id


def list_requests(status: str = "PENDING", limit: int = 100) -> list[dict]:
    with session_scope() as s:
        rows = s.execute(select(PasswordResetRequest, User.username, User.email)
                         .join(User, User.id == PasswordResetRequest.user_id)
                         .where(PasswordResetRequest.status == status)
                         .order_by(PasswordResetRequest.created_at.desc()).limit(limit)).all()
        return [{"id": r.id, "user_id": r.user_id, "username": uname, "has_email": bool(email),
                 "contact_phone": r.contact_phone, "status": r.status,
                 "created_at": r.created_at.isoformat() if r.created_at else None} for r, uname, email in rows]


def resolve(request_id: int, admin_id: int, status: str) -> bool:
    if status not in ("DONE", "DISMISSED"):
        raise ValueError("status")
    with session_scope() as s:
        r = s.get(PasswordResetRequest, request_id)
        if r is None or r.status != "PENDING":
            return False
        r.status, r.handled_by, r.handled_at = status, admin_id, datetime.now(timezone.utc)
        return True


def resolve_for_user(user_id: int, admin_id: int) -> int:
    """Đánh dấu DONE mọi yêu cầu đang chờ của tài khoản (khi admin đã đặt lại mật khẩu)."""
    n = 0
    with session_scope() as s:
        for r in s.scalars(select(PasswordResetRequest).where(
                PasswordResetRequest.user_id == user_id, PasswordResetRequest.status == "PENDING")):
            r.status, r.handled_by, r.handled_at = "DONE", admin_id, datetime.now(timezone.utc)
            n += 1
    return n
