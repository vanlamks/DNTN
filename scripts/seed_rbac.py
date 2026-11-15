"""Run after alembic upgrade head. Safe to repeat. Never creates default admin credentials."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # chạy được cả bằng `py scripts/<tên>.py`
from sqlalchemy import select
from src.persistence.db import session_scope
from src.persistence.schema import Permission, Role, RolePermission

PERMISSION_MATRIX = {
    'PREDICTION_CREATE': ('USER','STAFF','ANALYST','ADMIN'),
    'PREDICTION_READ': ('USER','STAFF','ANALYST','ADMIN'),
    'PREDICTION_HISTORY_READ': ('ANALYST','ADMIN'),
    'CUSTOMER_READ': ('STAFF','ANALYST','ADMIN'),
    'CUSTOMER_UPDATE': ('STAFF','ADMIN'),
    'CUSTOMER_PII_READ': ('ADMIN',),
    'ANALYTICS_VIEW': ('STAFF','ANALYST','ADMIN'),   # phân khúc, SHAP, tổng quan vận hành: nội bộ, không dành cho khách
    'MODEL_COMPARE_VIEW': ('STAFF','ANALYST','ADMIN'),
    'MODEL_CALIBRATION_VIEW': ('STAFF','ANALYST','ADMIN'),
    'MODEL_DISTRIBUTION_VIEW': ('STAFF','ANALYST','ADMIN'),
    'FAIRNESS_VIEW': ('ANALYST','ADMIN'),
    'DRIFT_VIEW': ('ANALYST','ADMIN'),
    'PREDICT_COMPARE_VIEW': ('ANALYST','ADMIN'),
    'MODEL_ACTIVATE': ('ADMIN',),
}

def seed(force: bool = False):
    """Mặc định chỉ cấp quyền cho quyền MỚI tạo, để không ghi đè chỉnh sửa của ADMIN trên giao diện.
    --force: áp lại toàn bộ ma trận mặc định."""
    with session_scope() as s:
        roles = {}
        for code in ['USER','STAFF','ANALYST','ADMIN']:
            role = s.scalars(select(Role).where(Role.code==code)).first()
            if role is None:
                role=Role(code=code,name=code)
                s.add(role)
                s.flush()
            roles[code]=role
        for code, allowed in PERMISSION_MATRIX.items():
            permission=s.scalars(select(Permission).where(Permission.code==code)).first()
            is_new = permission is None
            if permission is None:
                resource, action = code.split('_',1)
                permission=Permission(code=code,resource=resource.lower(),action=action.lower())
                s.add(permission)
                s.flush()
            for role_code in (allowed if (is_new or force) else ()):
                exists=s.get(RolePermission, {'role_id':roles[role_code].id,'permission_id':permission.id})
                if exists is None:
                    s.add(RolePermission(role_id=roles[role_code].id,permission_id=permission.id))
    print('Seeded 4 roles and',len(PERMISSION_MATRIX),'permissions')

if __name__=='__main__':
    import sys
    seed(force='--force' in sys.argv)
