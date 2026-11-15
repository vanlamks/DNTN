"""Truy vấn dùng lại cho API và báo cáo."""
import pandas as pd
from sqlalchemy import func, select

from src.persistence.db import get_engine, session_scope
from src.persistence.schema import (
    AuditLog, BootstrapResult, Customer, ModelMetric, PipelineRun, Prediction, SegmentProfile, User,
)

METRIC_COLS = ["auc_roc", "pr_auc", "precision", "recall", "f1", "ks_statistic"]


def _latest_run_per_seed():
    """Subquery: với mỗi seed chỉ lấy lần chạy mới nhất (tránh trùng khi chạy lại cùng seed)."""
    return (
        select(func.max(PipelineRun.id).label("run_id"))
        .group_by(PipelineRun.seed)
        .subquery()
    )


def _prediction_to_dict(p: Prediction) -> dict:
    return {
        "id": p.id,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "probability_default": p.probability_default,
        "credit_score": p.credit_score,
        "segment": p.segment,
        "risk_level": p.risk_level,
        "risk_label": p.risk_label,
        "algorithm": p.algorithm,
        "model_strategy": p.model_strategy,
        "model_version": p.model_version,
        "pipeline_run_id": p.pipeline_run_id,
        "input_data": p.input_data,
    }


def recent_predictions(limit: int = 50, include_owner: bool = False) -> list[dict]:
    """
    include_owner=True CHỈ dùng cho API xem toàn bộ lịch sử (cần PREDICTION_HISTORY_READ):
    thêm trường created_by = chủ của dự đoán (người tạo khi đã đăng nhập, hoặc tài khoản đã
    nhận dự đoán công khai; None = vẫn ẩn danh) để trang Admin hiển thị cột "Người tạo".
    """
    with session_scope() as s:
        rows = s.scalars(select(Prediction).order_by(Prediction.id.desc()).limit(limit)).all()
        out = []
        for p in rows:
            d = _prediction_to_dict(p)
            if include_owner:
                d["created_by"] = p.created_by if p.created_by is not None else p.claimed_by
            out.append(d)
        return out


def get_prediction(prediction_id: int) -> dict | None:
    with session_scope() as s:
        p = s.get(Prediction, prediction_id)
        return _prediction_to_dict(p) if p else None


def predictions_of_user(user_id: int, limit: int = 50) -> list[dict]:
    """
    Lịch sử dự đoán CỦA CHÍNH 1 người dùng — "của họ" = dự đoán do họ tạo khi đã đăng
    nhập (created_by) HOẶC dự đoán công khai họ đã nhận bằng claim_token (claimed_by).
    TUYỆT ĐỐI không suy ra từ SĐT/email/hồ sơ khách hàng: định danh gõ vào chưa được
    xác thực nên không chứng minh quyền sở hữu. user_id lấy từ JWT, không từ client.
    """
    with session_scope() as s:
        rows = s.scalars(
            select(Prediction)
            .where((Prediction.created_by == user_id) | (Prediction.claimed_by == user_id))
            .order_by(Prediction.id.desc()).limit(limit)
        ).all()
        return [_prediction_to_dict(p) for p in rows]


def prediction_belongs_to_user(prediction_id: int, user_id: int) -> bool | None:
    """True/False: dự đoán có thuộc về user (cùng định nghĩa như trên). None nếu không tồn tại."""
    with session_scope() as s:
        p = s.get(Prediction, prediction_id)
        if p is None:
            return None
        return p.created_by == user_id or p.claimed_by == user_id


def list_audit_logs(limit: int = 100, user_id: int | None = None, resource: str | None = None) -> list[dict]:
    """Audit log mới nhất trước — CHỈ ĐỌC (append-only, không có hàm update/delete)."""
    with session_scope() as s:
        stmt = select(AuditLog, User.username).outerjoin(User, User.id == AuditLog.user_id)
        if user_id is not None:
            stmt = stmt.where(AuditLog.user_id == user_id)
        if resource is not None:
            stmt = stmt.where(AuditLog.resource == resource)
        stmt = stmt.order_by(AuditLog.id.desc()).limit(limit)
        rows = s.execute(stmt).all()
        return [
            {
                "id": log.id, "user_id": log.user_id, "username": username,
                "action": log.action, "resource": log.resource, "resource_id": log.resource_id,
                "created_at": log.created_at.isoformat() if log.created_at else None,
                "ip_address": log.ip_address, "success": log.success,
                "request_id": log.request_id, "endpoint": log.endpoint, "http_method": log.http_method,
                "extra_data": log.extra_data,
            }
            for log, username in rows
        ]


def model_summary(seed: int | None = None) -> list[dict]:
    """Bảng chỉ số các mô hình của lần chạy mới nhất (của seed chỉ định, hoặc seed mới nhất)."""
    with session_scope() as s:
        if seed is None:
            run_id = s.scalar(select(func.max(PipelineRun.id)))
        else:
            run_id = s.scalar(select(func.max(PipelineRun.id)).where(PipelineRun.seed == seed))
        if run_id is None:
            return []
        rows = s.scalars(
            select(ModelMetric).where(ModelMetric.run_id == run_id)
            .order_by(ModelMetric.algorithm, ModelMetric.strategy)
        ).all()
        return [
            {"run_id": run_id, "algorithm": m.algorithm, "strategy": m.strategy,
             **{c: getattr(m, c) for c in METRIC_COLS}}
            for m in rows
        ]


def stability_summary() -> list[dict]:
    """Mean ± Std của các chỉ số qua các seed (mỗi seed lấy lần chạy mới nhất)."""
    latest = _latest_run_per_seed()
    stmt = (
        select(PipelineRun.seed, ModelMetric)
        .join(ModelMetric, ModelMetric.run_id == PipelineRun.id)
        .where(PipelineRun.id.in_(select(latest.c.run_id)))
    )
    with get_engine().connect() as conn:
        rows = conn.execute(stmt).mappings().all()
    if not rows:
        return []
    df = pd.DataFrame(
        [{"seed": r["seed"], "algorithm": r["algorithm"], "strategy": r["strategy"],
          **{c: r[c] for c in METRIC_COLS}} for r in rows]
    )
    grouped = df.groupby(["algorithm", "strategy"])[METRIC_COLS].agg(["mean", "std"]).reset_index()
    grouped.columns = ["algorithm", "strategy"] + [f"{c}_{stat}" for c, stat in grouped.columns[2:]]
    n_seeds = df.groupby(["algorithm", "strategy"])["seed"].nunique().reset_index(name="n_seeds")
    grouped = grouped.merge(n_seeds, on=["algorithm", "strategy"])

    out = []
    for row in grouped.to_dict("records"):
        rec: dict = {"algorithm": row["algorithm"], "strategy": row["strategy"],
                     "n_seeds": int(row["n_seeds"])}
        for c in METRIC_COLS:
            std = row[f"{c}_std"]
            rec[f"{c}_mean"] = float(row[f"{c}_mean"])
            rec[f"{c}_std"] = None if pd.isna(std) else float(std)
        out.append(rec)
    return out


def bootstrap_summary(seed: int | None = None) -> list[dict]:
    with session_scope() as s:
        if seed is None:
            run_id = s.scalar(select(func.max(PipelineRun.id)))
        else:
            run_id = s.scalar(select(func.max(PipelineRun.id)).where(PipelineRun.seed == seed))
        if run_id is None:
            return []
        rows = s.scalars(select(BootstrapResult).where(BootstrapResult.run_id == run_id)).all()
        return [
            {"run_id": run_id, "algorithm": b.algorithm, "mean_diff": b.mean_diff,
             "ci_lower": b.ci_lower, "ci_upper": b.ci_upper, "significant": b.significant}
            for b in rows
        ]


def segment_profiles(seed: int | None = None) -> list[dict]:
    with session_scope() as s:
        if seed is None:
            run_id = s.scalar(select(func.max(PipelineRun.id)))
        else:
            run_id = s.scalar(select(func.max(PipelineRun.id)).where(PipelineRun.seed == seed))
        if run_id is None:
            return []
        rows = s.scalars(
            select(SegmentProfile).where(SegmentProfile.run_id == run_id).order_by(SegmentProfile.segment)
        ).all()
        return [
            {"run_id": run_id, "segment": g.segment, "n_customers": g.n_customers,
             "default_rate": g.default_rate, "avg_limit_bal": g.avg_limit_bal,
             "avg_age": g.avg_age, "avg_pay_1": g.avg_pay_1,
             "avg_bill_amt1": g.avg_bill_amt1, "avg_pay_amt1": g.avg_pay_amt1}
            for g in rows
        ]
