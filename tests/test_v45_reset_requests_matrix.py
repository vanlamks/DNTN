"""Hàng đợi yêu cầu đặt lại mật khẩu + sửa ma trận phân quyền. Cần PostgreSQL (DATABASE_URL), chạy sau `alembic upgrade head` và seed_rbac."""
import os
import uuid

import pytest

pytest.importorskip("sqlalchemy")
pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="cần DATABASE_URL (PostgreSQL)")


def _make_user():
    from src.persistence.auth import hash_password
    from src.persistence.rbac import create_active_user
    name = "t_" + uuid.uuid4().hex[:10]
    return create_active_user(name, None, hash_password("matkhau-test-1"), "USER"), name


def test_request_dedupe_and_resolve():
    from src.persistence.reset_requests import create_request, list_requests, resolve, resolve_for_user
    uid, name = _make_user()
    r1 = create_request(uid)
    assert create_request(uid) == r1                       # không nhân bản yêu cầu đang chờ
    assert any(x["id"] == r1 and x["username"] == name for x in list_requests("PENDING"))
    assert resolve_for_user(uid, uid) == 1
    assert resolve(r1, uid, "DISMISSED") is False          # đã xử lý, không xử lý lại
    assert not any(x["id"] == r1 for x in list_requests("PENDING"))


def test_dismiss():
    from src.persistence.reset_requests import create_request, resolve
    uid, _ = _make_user()
    rid = create_request(uid)
    assert resolve(rid, uid, "DISMISSED") is True


def test_seed_does_not_override_admin_edits():
    from sqlalchemy import select
    from scripts.seed_rbac import seed
    from src.persistence.db import session_scope
    from src.persistence.schema import Permission, Role, RolePermission
    seed()
    with session_scope() as s:
        role = s.scalars(select(Role).where(Role.code == "STAFF")).first()
        perm = s.scalars(select(Permission).where(Permission.code == "MODEL_CALIBRATION_VIEW")).first()
        rp = s.get(RolePermission, {"role_id": role.id, "permission_id": perm.id})
        if rp is not None:
            s.delete(rp)                                   # admin bỏ tích
    seed()                                                 # chạy lại seed mặc định
    with session_scope() as s:
        assert s.get(RolePermission, {"role_id": role.id, "permission_id": perm.id}) is None
    seed(force=True)                                       # --force khôi phục mặc định
    with session_scope() as s:
        assert s.get(RolePermission, {"role_id": role.id, "permission_id": perm.id}) is not None
