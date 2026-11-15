from fastapi import APIRouter, Depends
from sqlalchemy import desc, select

from src.persistence.db import is_db_configured, session_scope
from src.persistence.schema import BootstrapResult, ModelMetric, PipelineRun

from backend.api.dependencies import require_permission

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"],
                   dependencies=[Depends(require_permission("ANALYTICS_VIEW"))])


@router.get("/summary")
def get_summary():
    """So sánh Baseline vs Segmented của lần chạy pipeline mới nhất (đọc từ model_metrics, bootstrap_results)."""
    if not is_db_configured():
        return {"run": None, "baseline_vs_segmented": [], "bootstrap": [], "note": "Chưa cấu hình DATABASE_URL"}
    try:
        with session_scope() as db:
            run = db.execute(select(PipelineRun).order_by(desc(PipelineRun.is_active), desc(PipelineRun.id)).limit(1)).scalar_one_or_none()
            if run is None:
                return {"run": None, "baseline_vs_segmented": [], "bootstrap": [],
                        "note": "Chưa có kết quả pipeline. Chạy: python main.py --save-db"}
            metrics = db.execute(select(ModelMetric).where(ModelMetric.run_id == run.id).order_by(ModelMetric.algorithm, ModelMetric.strategy)).scalars().all()
            boots = db.execute(select(BootstrapResult).where(BootstrapResult.run_id == run.id)).scalars().all()
            return {
                "run": {"id": run.id, "seed": run.seed, "n_pca_components": run.n_pca_components,
                        "n_clusters": run.n_clusters, "created_at": run.created_at.isoformat() if run.created_at else None},
                "baseline_vs_segmented": [{"algorithm": m.algorithm, "strategy": m.strategy, "auc_roc": m.auc_roc, "pr_auc": m.pr_auc,
                                           "precision": m.precision, "recall": m.recall, "f1": m.f1, "ks": m.ks_statistic} for m in metrics],
                "bootstrap": [{"algorithm": b.algorithm, "mean_diff": b.mean_diff, "ci_lower": b.ci_lower,
                               "ci_upper": b.ci_upper, "significant": b.significant} for b in boots],
                "note": "Kết quả trên tập test của lần chạy pipeline, không phải tỷ lệ vỡ nợ của khách web.",
            }
    except Exception as exc:  # DB tắt không được làm sập trang
        return {"run": None, "baseline_vs_segmented": [], "bootstrap": [], "note": f"Không đọc được PostgreSQL: {type(exc).__name__}"}
