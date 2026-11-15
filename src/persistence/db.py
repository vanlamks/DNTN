"""
Kết nối PostgreSQL (SQLAlchemy 2.x + psycopg 3).

Cấu hình qua file .env ở thư mục gốc project:
    DATABASE_URL=postgresql+psycopg://postgres:MAT_KHAU@localhost:5432/credit_risk
Nếu mật khẩu có ký tự đặc biệt (@ : / # %) phải mã hoá URL, vd. @ -> %40.
"""
import os
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError(
            "Chưa cấu hình DATABASE_URL. Tạo file .env ở thư mục gốc (xem .env.example)."
        )
    return url


def is_db_configured() -> bool:
    return bool(os.getenv("DATABASE_URL", "").strip())


def get_engine() -> Engine:
    global _engine, _session_factory
    if _engine is None:
        _engine = create_engine(
            get_database_url(),
            pool_pre_ping=True,
            connect_args={"connect_timeout": 3},  # không treo request quá lâu nếu DB tắt
        )
        _session_factory = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


@contextmanager
def session_scope():
    """Mở session, tự commit khi xong, rollback khi lỗi."""
    get_engine()
    assert _session_factory is not None
    session = _session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_connection() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False