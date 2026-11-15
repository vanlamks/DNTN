"""Privacy-preserving operational reporting, protected by server-side permissions."""
import os
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select, func
from backend.api.dependencies import require_permission, get_current_user, audit_ctx
from src.persistence.audit import write_audit_log
from src.persistence.rbac import get_user_roles
from src.persistence.db import session_scope
from src.persistence.schema import Prediction, AuditLog, User, Customer

router = APIRouter(prefix="/api/v1/operations", tags=["Operations"])
# Nhóm nhỏ hơn ngưỡng này bị ẩn để tránh suy ra cá nhân. Mặc định 5; khi thử nghiệm với ít dữ liệu đặt DASHBOARD_MIN_CELL=1 trong .env.
MIN_CELL = max(1, int(os.getenv("DASHBOARD_MIN_CELL", "5")))

@router.get("/portfolio")
def portfolio(request: Request, user=Depends(require_permission("ANALYTICS_VIEW"))):
    """Counts of actual WEB predictions, not historical test set; no identifiers or inputs."""
    with session_scope() as db:
        total = db.scalar(select(func.count(Prediction.id))) or 0
        by_level = db.execute(select(Prediction.risk_level, func.count(Prediction.id)).group_by(Prediction.risk_level).order_by(Prediction.risk_level)).all()
        by_segment = db.execute(select(Prediction.segment, func.count(Prediction.id)).group_by(Prediction.segment).order_by(Prediction.segment)).all()
        mean_pd = db.scalar(select(func.avg(Prediction.probability_default)))
    write_audit_log("VIEW_PORTFOLIO", "predictions", user_id=user.id, **audit_ctx(request))
    # Small cells suppressed to prevent individual inference.
    return {"total": total, "mean_pd": float(mean_pd) if mean_pd is not None and total >= MIN_CELL else None,
            "by_level": [{"level": int(k), "count": int(n) if n >= MIN_CELL else None} for k,n in by_level],
            "by_segment": [{"segment": int(k), "name": _seg_name(int(k)), "count": int(n) if n >= MIN_CELL else None} for k,n in by_segment],
            "note": "Dữ liệu dự báo trên website, KHÔNG phải tỷ lệ vỡ nợ thực tế. Ẩn nhóm dưới " + str(MIN_CELL) + " hồ sơ."}

@router.get("/audit")
def audit(request: Request, limit: int = Query(50, ge=1, le=200), user=Depends(get_current_user)):
    if "ADMIN" not in get_user_roles(user.id):
        raise HTTPException(status_code=403, detail="Chỉ quản trị viên được xem nhật ký")
    with session_scope() as db:
        records = db.execute(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).scalars().all()
        rows = [{"id":r.id, "created_at":r.created_at.isoformat() if r.created_at else None,
                 "actor_id":r.user_id,"action":r.action,"resource":r.resource,
                 "success":r.success,"endpoint":r.endpoint,"request_id":r.request_id} for r in records]
    write_audit_log("VIEW_AUDIT", "audit_logs", user_id=user.id, **audit_ctx(request))
    return {"rows":rows}


def _seg_name(segment_id: int) -> str:
    """Tên phân khúc từ bộ xếp nhóm đang nạp (V30); -1 = dự đoán cũ chưa được xếp nhóm."""
    if segment_id < 0:
        return "Chưa xếp nhóm"
    try:
        from backend.services.model_loader import registry
        for p in (getattr(registry, "segmenter", None) or {}).get("profiles", []):
            if p["id"] == segment_id:
                return p["name"]
    except Exception:  # noqa: BLE001
        pass
    return f"Phân khúc {segment_id}"


def _sup(n: int):
    """Che nhóm dưới 5 hồ sơ để tránh suy ra cá nhân."""
    return int(n) if n >= MIN_CELL else None


def _parse_day(v: str | None, name: str):
    from datetime import date
    if not v:
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"{name} phải có dạng YYYY-MM-DD")


@router.get("/overview")
def overview(request: Request, days: int = Query(30, ge=7, le=180),
             date_from: str | None = Query(None, description="YYYY-MM-DD, bao gồm"),
             date_to: str | None = Query(None, description="YYYY-MM-DD, bao gồm"),
             user=Depends(require_permission("ANALYTICS_VIEW"))):
    """Báo cáo tổng quan cho ADMIN/STAFF/ANALYST: chỉ số tổng hợp, không có định danh hay dữ liệu đầu vào.

    Khoảng thời gian: mặc định `days` ngày gần nhất; hoặc truyền date_from/date_to (tối đa 366 ngày).
    Mọi chỉ số (PD trung bình, mức rủi ro, phân khúc, mô hình, xu hướng) tính TRONG khoảng đã chọn và có
    so sánh với khoảng liền trước cùng độ dài. `total` là tổng của mọi thời gian.
    """
    from datetime import datetime, timedelta, timezone, time as dtime
    d_from, d_to = _parse_day(date_from, "date_from"), _parse_day(date_to, "date_to")
    now = datetime.now(timezone.utc)
    if d_from or d_to:
        d_to = d_to or now.date()
        d_from = d_from or (d_to - timedelta(days=days - 1))
        if d_from > d_to:
            raise HTTPException(status_code=422, detail="date_from phải trước hoặc bằng date_to")
        if (d_to - d_from).days + 1 > 366:
            raise HTTPException(status_code=422, detail="Khoảng thời gian tối đa 366 ngày")
        start = datetime.combine(d_from, dtime.min, tzinfo=timezone.utc)
        end = datetime.combine(d_to + timedelta(days=1), dtime.min, tzinfo=timezone.utc)
    else:
        end = now
        start = now - timedelta(days=days)
    span = end - start
    prev_start, prev_end = start - span, start
    in_range = (Prediction.created_at >= start) & (Prediction.created_at < end)
    in_prev = (Prediction.created_at >= prev_start) & (Prediction.created_at < prev_end)
    roles = get_user_roles(user.id)
    with session_scope() as db:
        total_all = db.scalar(select(func.count(Prediction.id))) or 0
        n = db.scalar(select(func.count(Prediction.id)).where(in_range)) or 0
        n_prev = db.scalar(select(func.count(Prediction.id)).where(in_prev)) or 0
        mean_pd = db.scalar(select(func.avg(Prediction.probability_default)).where(in_range))
        mean_prev = db.scalar(select(func.avg(Prediction.probability_default)).where(in_prev))
        high = db.scalar(select(func.count(Prediction.id)).where(in_range, Prediction.risk_level >= 4)) or 0
        high_prev = db.scalar(select(func.count(Prediction.id)).where(in_prev, Prediction.risk_level >= 4)) or 0
        day = func.date(Prediction.created_at)
        trend = db.execute(select(day, func.count(Prediction.id), func.avg(Prediction.probability_default))
                           .where(in_range).group_by(day).order_by(day)).all()
        lvl = db.execute(select(Prediction.risk_level, func.count(Prediction.id), func.avg(Prediction.probability_default))
                         .where(in_range).group_by(Prediction.risk_level).order_by(Prediction.risk_level)).all()
        seg = db.execute(select(Prediction.segment, func.count(Prediction.id), func.avg(Prediction.probability_default))
                         .where(in_range).group_by(Prediction.segment).order_by(Prediction.segment)).all()
        ver = db.execute(select(Prediction.model_version, func.count(Prediction.id))
                         .where(in_range).group_by(Prediction.model_version)).all()
        ok = lambda cnt: cnt >= MIN_CELL  # noqa: E731
        out = {
            "min_cell": MIN_CELL, "window_days": max(1, round(span.total_seconds() / 86400)),
            "date_from": start.date().isoformat(), "date_to": (end - timedelta(seconds=1)).date().isoformat(),
            "total": total_all, "recent": n,
            "previous": {"count": _sup(n_prev),
                         "mean_pd": float(mean_prev) if mean_prev is not None and ok(n_prev) else None,
                         "high_risk_share": (high_prev / n_prev) if ok(n_prev) else None},
            "mean_pd": float(mean_pd) if mean_pd is not None and ok(n) else None,
            "high_risk_share": (high / n) if ok(n) else None,
            "trend": [{"date": str(d), "count": _sup(c), "mean_pd": float(a) if ok(c) else None} for d, c, a in trend],
            "by_level": [{"level": int(k), "count": _sup(c), "mean_pd": float(a) if ok(c) else None} for k, c, a in lvl],
            "by_segment": [{"segment": int(k), "name": _seg_name(int(k)), "count": _sup(c), "mean_pd": float(a) if ok(c) else None} for k, c, a in seg],
            "by_model": [{"model": v or "?", "count": _sup(c)} for v, c in ver],
            "note": "Dữ liệu dự báo trên website, KHÔNG phải tỷ lệ vỡ nợ thực tế. Ẩn nhóm dưới " + str(MIN_CELL) + " hồ sơ.",
        }
        if "ADMIN" in roles:  # thống kê tài khoản chỉ dành cho quản trị
            out["accounts"] = {
                "users": db.scalar(select(func.count(User.id))) or 0,
                "active": db.scalar(select(func.count(User.id)).where(User.status == "ACTIVE")) or 0,
                "customers": db.scalar(select(func.count(Customer.id))) or 0,
                "failed_audit_7d": db.scalar(select(func.count(AuditLog.id)).where(
                    AuditLog.success.is_(False), AuditLog.created_at >= datetime.now(timezone.utc) - timedelta(days=7))) or 0,
            }
    write_audit_log("VIEW_OVERVIEW", "predictions", user_id=user.id, **audit_ctx(request))
    return out
