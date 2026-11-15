"""
Tạo tài khoản THỬ NGHIỆM cho từng vai trò (chỉ dùng môi trường phát triển/kiểm thử):
  admin_test / staff_test / analyst_test / khach_test  (mật khẩu mặc định in ra màn hình, đổi bằng --password hoặc ENV)

Chạy sau `alembic upgrade head` và `python scripts/seed_rbac.py`. An toàn khi chạy lại (không tạo trùng; tài khoản đã có
chỉ được bổ sung vai trò còn thiếu, KHÔNG đổi mật khẩu). Từ chối chạy nếu APP_ENV=production.
KHÔNG dùng các mật khẩu này ở môi trường thật.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from sqlalchemy import select  # noqa: E402

from src.persistence.auth import hash_password  # noqa: E402
from src.persistence.db import session_scope  # noqa: E402
from src.persistence.schema import Role, User, UserRole  # noqa: E402

ACCOUNTS = [  # (username, email, vai trò)
    ("admin_test", "admin_test@example.com", "ADMIN"),
    ("staff_test", "staff_test@example.com", "STAFF"),
    ("analyst_test", "analyst_test@example.com", "ANALYST"),
    ("khach_test", "khach_test@example.com", "USER"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--password", default=os.getenv("TEST_ACCOUNT_PASSWORD", "Test@12345"))
    a = ap.parse_args()
    if os.getenv("APP_ENV", "").lower() in ("prod", "production"):
        sys.exit("Từ chối: APP_ENV=production. Không tạo tài khoản thử nghiệm ở môi trường thật.")
    if len(a.password) < 8:
        sys.exit("Mật khẩu tối thiểu 8 ký tự")
    pw_hash = hash_password(a.password)
    with session_scope() as s:
        roles = {r.code: r for r in s.scalars(select(Role)).all()}
        if not {"USER", "STAFF", "ANALYST", "ADMIN"} <= set(roles):
            sys.exit("Chưa seed vai trò. Chạy: python scripts/seed_rbac.py")
        for username, email, role_code in ACCOUNTS:
            user = s.scalars(select(User).where(User.username == username)).first()
            created = user is None
            if created:
                user = User(username=username, email=email, password_hash=pw_hash, status="ACTIVE")
                s.add(user)
                s.flush()
            has = s.scalars(select(UserRole).where(UserRole.user_id == user.id, UserRole.role_id == roles[role_code].id)).first()
            if has is None:
                s.add(UserRole(user_id=user.id, role_id=roles[role_code].id))
            print(f"{'TẠO MỚI ' if created else 'ĐÃ CÓ   '} {username:14s} vai trò {role_code}")
    print(f"\nMật khẩu cho tài khoản MỚI tạo: {a.password}   (đăng nhập bằng username hoặc email)")


if __name__ == "__main__":
    main()
