"""Fast offline checks. Full permission matrix requires PostgreSQL integration tests."""
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from backend.api.routes import user_admin
from scripts.seed_rbac import PERMISSION_MATRIX


def test_roles_have_explicit_grants():
    assert 'USER' in PERMISSION_MATRIX['PREDICTION_CREATE']
    assert 'USER' not in PERMISSION_MATRIX['MODEL_COMPARE_VIEW']
    assert 'ANALYST' in PERMISSION_MATRIX['MODEL_COMPARE_VIEW']
    assert 'STAFF' not in PERMISSION_MATRIX['FAIRNESS_VIEW']
    assert PERMISSION_MATRIX['CUSTOMER_PII_READ'] == ('ADMIN',)
    assert PERMISSION_MATRIX['MODEL_ACTIVATE'] == ('ADMIN',)


def test_admin_guard_denies_other_roles(monkeypatch):
    monkeypatch.setattr(user_admin, 'get_user_roles', lambda _: ['USER'])
    with pytest.raises(HTTPException) as exc:
        user_admin.admin_only(SimpleNamespace(id=1))
    assert exc.value.status_code == 403


def test_admin_guard_allows_admin(monkeypatch):
    monkeypatch.setattr(user_admin, 'get_user_roles', lambda _: ['USER','ADMIN'])
    u = SimpleNamespace(id=2)
    assert user_admin.admin_only(u) is u


def test_frontend_guard_and_backend_admin_routes_present():
    from pathlib import Path
    app = Path('frontend/src/App.jsx').read_text(encoding='utf-8')
    assert 'ProtectedRoute role="ADMIN"' in app
    assert 'ProtectedRoute permission="MODEL_COMPARE_VIEW"' in app
    assert 'ProtectedRoute permission="CUSTOMER_READ" staffOnly' in app
    main = Path('backend/main.py').read_text(encoding='utf-8')
    assert 'app.include_router(user_admin.router)' in main


def test_analytics_view_scope():
    assert PERMISSION_MATRIX['ANALYTICS_VIEW'] == ('STAFF','ANALYST','ADMIN')
    assert 'USER' not in PERMISSION_MATRIX['ANALYTICS_VIEW']
    assert 'STAFF' in PERMISSION_MATRIX['MODEL_COMPARE_VIEW']       # nhân viên được xem so sánh/hiệu chỉnh/phân bổ
    assert 'STAFF' not in PERMISSION_MATRIX['FAIRNESS_VIEW']        # kiểm toán công bằng chỉ analyst/admin
