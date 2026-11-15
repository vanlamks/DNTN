"""Database-backed RBAC; fail closed if roles/permissions are not seeded."""
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from src.persistence.db import session_scope
from src.persistence.schema import User, Role, Permission, UserRole, RolePermission


def get_user_by_id(user_id: int):
    with session_scope() as s:
        return s.get(User, user_id)


def get_user_by_username_or_email(identifier: str | None):
    if not identifier:
        return None
    with session_scope() as s:
        return s.scalars(select(User).where(or_(User.username == identifier, User.email == identifier))).first()


def get_user_by_login_identifier(identifier: str | None):
    """
    Đăng nhập bằng username, email tài khoản, HOẶC SĐT/Email trong hồ sơ khách hàng đã gắn với tài khoản.
    Khách chỉ cần nhớ 1 trong 2 (SĐT hoặc Gmail). Username/email tài khoản được ưu tiên khớp trước.
    """
    user = get_user_by_username_or_email(identifier)
    if user is not None or not identifier:
        return user
    from src.persistence.customers import _clean
    from src.persistence.schema import Customer
    ident = identifier.strip()
    with session_scope() as s:
        for field in ("email", "phone"):
            value = _clean(ident, field_name=field)
            if not value or (field == "email" and "@" not in value) or (field == "phone" and "@" in ident):
                continue
            uid = s.scalars(select(Customer.user_id).where(getattr(Customer, field) == value, Customer.user_id.is_not(None))).first()
            if uid is not None:
                return s.get(User, uid)
    return None


def get_user_roles(user_id: int) -> list[str]:
    with session_scope() as s:
        return list(s.scalars(select(Role.code).join(UserRole, Role.id == UserRole.role_id).where(UserRole.user_id == user_id)).all())


def get_user_permissions(user_id: int) -> set[str]:
    with session_scope() as s:
        return set(s.scalars(select(Permission.code).join(RolePermission, Permission.id == RolePermission.permission_id).join(UserRole, UserRole.role_id == RolePermission.role_id).where(UserRole.user_id == user_id)).all())


def has_permission(user_id: int, code: str) -> bool:
    return code in get_user_permissions(user_id)


def create_active_user(username: str, email: str | None, password_hash: str, role_code: str = 'USER') -> int:
    if role_code != 'USER':
        raise ValueError('Self-service registration may only create USER accounts')
    try:
        with session_scope() as s:
            role = s.scalars(select(Role).where(Role.code == 'USER')).first()
            if role is None:
                raise RuntimeError('RBAC has not been seeded: run scripts/seed_rbac.py')
            user = User(username=username, email=email, password_hash=password_hash, status='ACTIVE')
            s.add(user)
            s.flush()
            s.add(UserRole(user_id=user.id, role_id=role.id))
            return int(user.id)
    except IntegrityError as exc:
        raise ValueError('Username or email already exists') from exc


def set_user_password(user_id: int, password_hash: str) -> bool:
    """Ghi mật khẩu đã băm mới cho tài khoản. Trả False nếu không có tài khoản."""
    with session_scope() as s:
        user = s.get(User, user_id)
        if user is None:
            return False
        user.password_hash = password_hash
        return True
