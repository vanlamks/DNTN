"""Đọc lại dữ liệu đã lưu trong PostgreSQL: lịch sử dự đoán và kết quả pipeline."""
from fastapi import APIRouter, HTTPException, Query, Depends
import logging
from backend.api.dependencies import require_permission

from src.persistence import queries
from src.persistence.db import is_db_configured

router = APIRouter(prefix="/api/v1/results", tags=["Results"],
                   dependencies=[Depends(require_permission("PREDICTION_HISTORY_READ"))])


def _require_db():
    if not is_db_configured():
        raise HTTPException(status_code=503, detail="Chưa cấu hình DATABASE_URL trong .env")


def _safe(fn, *args, **kwargs):
    _require_db()
    try:
        return fn(*args, **kwargs)
    except Exception:
        logging.getLogger(__name__).exception("Results query failure")
        raise HTTPException(status_code=503, detail="Dịch vụ dữ liệu tạm thời không khả dụng")


@router.get("/predictions")
def list_predictions(limit: int = Query(50, ge=1, le=500)):
    return _safe(queries.recent_predictions, limit)


@router.get("/predictions/{prediction_id}")
def get_prediction(prediction_id: int):
    row = _safe(queries.get_prediction, prediction_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự đoán")
    return row


@router.get("/models")
def models(seed: int | None = None):
    return _safe(queries.model_summary, seed)


@router.get("/stability")
def stability():
    return _safe(queries.stability_summary)


@router.get("/bootstrap")
def bootstrap(seed: int | None = None):
    return _safe(queries.bootstrap_summary, seed)


@router.get("/segments")
def segments(seed: int | None = None):
    return _safe(queries.segment_profiles, seed)
