"""ADMIN-only account management. Never exposes password hashes or customer PII."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select, func
from backend.api.dependencies import get_current_user, audit_ctx
from src.persistence.db import session_scope
from src.persistence.schema import User, Role, UserRole, Permission, RolePermission
from src.persistence.rbac import get_user_roles
from src.persistence.audit import write_audit_log
from src.persistence.reset_requests import list_requests, resolve, resolve_for_user

router = APIRouter(prefix='/api/v1/admin/users', tags=['Admin Users'])
ROLE_CODES = {'USER', 'STAFF', 'ANALYST', 'ADMIN'}


def admin_only(user=Depends(get_current_user)):
    if 'ADMIN' not in get_user_roles(user.id):
        raise HTTPException(403, 'Chỉ ADMIN được quản lý tài khoản')
    return user


class RoleChange(BaseModel):
    role: str


class StatusChange(BaseModel):
    status: str


EDITABLE_ROLES = ('USER', 'STAFF', 'ANALYST')   # cột ADMIN bị khoá: tránh admin tự tước quyền của chính mình


@router.get('/permissions-matrix')
def permissions_matrix(request: Request, admin=Depends(admin_only)):
    """Ma trận phân quyền đọc thẳng từ CSDL (roles, permissions, role_permissions)."""
    with session_scope() as s:
        roles = [r for (r,) in s.execute(select(Role.code).order_by(Role.id))]
        perms = [p for (p,) in s.execute(select(Permission.code).order_by(Permission.code))]
        grants: dict[str, list[str]] = {}
        for pcode, rcode in s.execute(select(Permission.code, Role.code)
                                      .join(RolePermission, RolePermission.permission_id == Permission.id)
                                      .join(Role, Role.id == RolePermission.role_id)):
            grants.setdefault(pcode, []).append(rcode)
    write_audit_log('VIEW_PERMISSION_MATRIX', 'roles', user_id=admin.id, **audit_ctx(request))
    return {'roles': roles, 'editable_roles': list(EDITABLE_ROLES),
            'permissions': [{'code': c, 'roles': sorted(grants.get(c, []))} for c in perms]}


class MatrixUpdate(BaseModel):
    grants: dict[str, list[str]]   # {mã quyền: [vai trò được cấp]}; chỉ xét USER/STAFF/ANALYST


@router.put('/permissions-matrix')
def update_permissions_matrix(body: MatrixUpdate, request: Request, admin=Depends(admin_only)):
    """Lưu ma trận phân quyền do ADMIN chỉnh. Cột ADMIN không đổi được. Có hiệu lực ở lần đăng nhập kế tiếp của người bị ảnh hưởng."""
    changes: list[str] = []
    with session_scope() as s:
        roles = {r.code: r for r in s.scalars(select(Role))}
        perms = {p.code: p for p in s.scalars(select(Permission))}
        for code, wanted in body.grants.items():
            if code not in perms:
                raise HTTPException(422, f'Quyền không tồn tại: {code}')
            bad = [r for r in wanted if r not in roles]
            if bad:
                raise HTTPException(422, f'Vai trò không hợp lệ: {bad[0]}')
            for rc in EDITABLE_ROLES:
                if rc not in roles:
                    continue
                key = {'role_id': roles[rc].id, 'permission_id': perms[code].id}
                existing = s.get(RolePermission, key)
                if rc in wanted and existing is None:
                    s.add(RolePermission(**key)); changes.append(f'+{rc}:{code}')
                elif rc not in wanted and existing is not None:
                    s.delete(existing); changes.append(f'-{rc}:{code}')
    write_audit_log('UPDATE_PERMISSION_MATRIX', 'roles', user_id=admin.id,
                    extra_data={'changes': changes[:50]}, **audit_ctx(request))
    return {'ok': True, 'changed': len(changes), 'changes': changes}


@router.get('/reset-requests')
def reset_requests(request: Request, admin=Depends(admin_only)):
    write_audit_log('VIEW_RESET_REQUESTS', 'users', user_id=admin.id, **audit_ctx(request))
    return {'requests': list_requests('PENDING')}


@router.post('/reset-requests/{req_id}/dismiss')
def dismiss_reset_request(req_id: int, request: Request, admin=Depends(admin_only)):
    if not resolve(req_id, admin.id, 'DISMISSED'):
        raise HTTPException(404, 'Không có yêu cầu đang chờ này')
    write_audit_log('DISMISS_RESET_REQUEST', 'users', resource_id=str(req_id), user_id=admin.id, **audit_ctx(request))
    return {'ok': True}


@router.get('')
def users(request: Request, admin=Depends(admin_only)):
    with session_scope() as s:
        rows = s.execute(select(User).order_by(User.id.desc()).limit(200)).scalars().all()
        roles = dict()
        for user_id, code in s.execute(select(UserRole.user_id, Role.code).join(Role, Role.id == UserRole.role_id)):
            roles.setdefault(user_id, []).append(code)
        output = [{'id': u.id, 'username': u.username, 'status': u.status,
                   'roles': sorted(roles.get(u.id, [])), 'created_at':u.created_at.isoformat() if u.created_at else None}
                  for u in rows]
    write_audit_log('VIEW_USERS', 'users', user_id=admin.id, **audit_ctx(request))
    return {'users': output, 'available_roles': sorted(ROLE_CODES)}


@router.post('/{user_id}/roles')
def add_role(user_id: int, body: RoleChange, request: Request, admin=Depends(admin_only)):
    code = body.role.upper()
    if code not in ROLE_CODES: raise HTTPException(422, 'Vai trò không hợp lệ')
    with session_scope() as s:
        user, role = s.get(User,user_id), s.scalar(select(Role).where(Role.code == code))
        if user is None: raise HTTPException(404, 'Không tìm thấy người dùng')
        if role is None: raise HTTPException(409, 'Chưa seed RBAC')
        if s.get(UserRole, {'user_id':user_id,'role_id':role.id}) is None:
            s.add(UserRole(user_id=user_id,role_id=role.id))
    write_audit_log('GRANT_ROLE','users',resource_id=str(user_id),user_id=admin.id,**audit_ctx(request))
    return {'ok': True, 'role':code}


@router.delete('/{user_id}/roles/{role_code}')
def remove_role(user_id: int, role_code: str, request: Request, admin=Depends(admin_only)):
    code = role_code.upper()
    if code not in ROLE_CODES: raise HTTPException(422, 'Vai trò không hợp lệ')
    with session_scope() as s:
        role = s.scalar(select(Role).where(Role.code==code))
        if s.get(User,user_id) is None: raise HTTPException(404, 'Không tìm thấy người dùng')
        if role is None: raise HTTPException(404, 'Vai trò không tồn tại')
        association = s.get(UserRole,{'user_id':user_id,'role_id':role.id})
        if association is None: raise HTTPException(404, 'Tài khoản chưa có vai trò này')
        if code == 'ADMIN':
            # Prevent last admin removal including own admin role.
            n = s.scalar(select(func.count(UserRole.user_id)).join(User, User.id==UserRole.user_id)
                         .where(UserRole.role_id == role.id,User.status=='ACTIVE'))
            if n <= 1 and s.get(User,user_id).status == 'ACTIVE':
                raise HTTPException(409,'Không thể xóa ADMIN đang hoạt động cuối cùng')
        s.delete(association)
    write_audit_log('REVOKE_ROLE','users',resource_id=str(user_id),user_id=admin.id,**audit_ctx(request))
    return {'ok':True}


@router.put('/{user_id}/status')
def update_status(user_id: int, body: StatusChange, request: Request, admin=Depends(admin_only)):
    if body.status not in {'ACTIVE','DISABLED'}: raise HTTPException(422,'Trạng thái không hợp lệ')
    with session_scope() as s:
        user = s.get(User,user_id)
        if user is None: raise HTTPException(404,'Không tìm thấy người dùng')
        if user.id == admin.id and body.status == 'DISABLED':
            raise HTTPException(409,'Không thể tự khóa tài khoản ADMIN đang dùng')
        if body.status == 'DISABLED':
            admin_role = s.scalar(select(Role).where(Role.code=='ADMIN'))
            if admin_role and s.get(UserRole,{'user_id':user_id,'role_id':admin_role.id}):
                n = s.scalar(select(func.count(UserRole.user_id)).join(User,User.id==UserRole.user_id)
                             .where(UserRole.role_id==admin_role.id,User.status=='ACTIVE'))
                if n <= 1: raise HTTPException(409,'Không thể khóa ADMIN đang hoạt động cuối cùng')
        user.status = body.status
    write_audit_log('CHANGE_USER_STATUS','users',resource_id=str(user_id),user_id=admin.id,**audit_ctx(request))
    return {'ok':True,'status':body.status}


@router.post('/{user_id}/reset-password')
def admin_reset_password(user_id: int, request: Request, admin=Depends(admin_only)):
    """ADMIN đặt lại mật khẩu cho tài khoản (nhân viên/analyst/khách quên mật khẩu, chưa có email). Mật khẩu tạm chỉ hiện MỘT lần."""
    import secrets
    from src.persistence.auth import hash_password
    from src.persistence.rbac import get_user_by_id, set_user_password
    target = get_user_by_id(user_id)
    if target is None:
        raise HTTPException(404, 'Không tìm thấy tài khoản')
    if user_id == admin.id:
        raise HTTPException(400, 'Hãy dùng chức năng đổi mật khẩu cho chính mình')
    alphabet = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    temp = ''.join(secrets.choice(alphabet) for _ in range(12))
    set_user_password(user_id, hash_password(temp))
    resolve_for_user(user_id, admin.id)
    write_audit_log('ADMIN_RESET_PASSWORD', 'users', resource_id=str(user_id), user_id=admin.id, **audit_ctx(request))  # KHÔNG ghi mật khẩu
    return {'username': target.username, 'temporary_password': temp,
            'note': 'Gửi mật khẩu này cho người dùng qua kênh riêng; yêu cầu họ đổi ngay sau khi đăng nhập.'}
