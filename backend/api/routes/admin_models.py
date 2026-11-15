"""Role-protected model quality dashboard using offline, held-out experiment results.
No customer-level input and no SHAP raw values exposed here.
"""
import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from backend.api.dependencies import require_permission
from src.persistence.audit import write_audit_log

router=APIRouter(prefix="/api/v1/admin/models", tags=["Admin Models"])
DRIFT_REF=Path(__file__).resolve().parents[3]/"models/v4/drift_reference.json"
REPORT=Path(__file__).resolve().parents[3]/"outputs/v4/metrics.json"

def read_metrics():
    if not REPORT.exists():
        raise HTTPException(status_code=503,detail="Chưa có kết quả huấn luyện V4")
    return json.loads(REPORT.read_text(encoding="utf-8"))

@router.get("/compare", dependencies=[Depends(require_permission("MODEL_COMPARE_VIEW"))])
def compare(seed: int | None=None):
    rows=read_metrics()["results"]
    return {"source":"offline_test", "rows":[{k:v for k,v in r.items() if k not in ("fairness","calibration_bins","risk_levels")} for r in rows if seed is None or r["seed"]==seed]}

@router.get("/{algorithm}/calibration",dependencies=[Depends(require_permission("MODEL_CALIBRATION_VIEW"))])
def calibration(algorithm: str, seed: int=42):
    for r in read_metrics()["results"]:
        if r["algorithm"]==algorithm and r["seed"]==seed:
            return {"algorithm":algorithm,"seed":seed,"brier":r["brier"],"brier_raw":r["brier_raw"],"ece":r["ece"],"bins":r["calibration_bins"]}
    raise HTTPException(404,"Không có kết quả")

@router.get("/{algorithm}/distribution",dependencies=[Depends(require_permission("MODEL_DISTRIBUTION_VIEW"))])
def distribution(algorithm: str, seed: int=42):
    for r in read_metrics()["results"]:
        if r["algorithm"]==algorithm and r["seed"]==seed:
            return {"algorithm":algorithm,"seed":seed,"levels":r["risk_levels"]}
    raise HTTPException(404,"Không có kết quả")

@router.get("/{algorithm}/fairness",dependencies=[Depends(require_permission("FAIRNESS_VIEW"))])
def fairness(algorithm: str, seed: int=42):
    for r in read_metrics()["results"]:
        if r["algorithm"]==algorithm and r["seed"]==seed:
            return {"algorithm":algorithm,"seed":seed,"groups":r["fairness"],"disclaimer":"Các nhóm chỉ dùng kiểm toán; không làm đầu vào mô hình V4"}
    raise HTTPException(404,"Không có kết quả")


@router.get("/drift", dependencies=[Depends(require_permission("DRIFT_VIEW"))])
def drift(days: int = Query(30, ge=1, le=365), demo: bool = False):
    """PSI của dữ liệu đầu vào các dự đoán gần đây so với dữ liệu huấn luyện.
    demo=true: dùng lô MÔ PHỎNG có chủ đích lệch (chỉ để minh hoạ/chụp báo cáo, không phải khách thật)."""
    from datetime import datetime, timedelta, timezone
    from src.monitoring.drift import compute_drift, synthetic_shift
    if not DRIFT_REF.exists():
        raise HTTPException(503, "Chưa có tham chiếu trôi dữ liệu. Chạy: python -m scripts.build_drift_reference")
    ref = json.loads(DRIFT_REF.read_text(encoding="utf-8"))
    if demo:
        from src.data.load_data import load_raw_data
        rows = synthetic_shift(load_raw_data()).to_dict("records")
        source = "demo_synthetic"
    else:
        from sqlalchemy import select
        from src.persistence.db import session_scope
        from src.persistence.schema import Prediction
        since = datetime.now(timezone.utc) - timedelta(days=days)
        with session_scope() as s:
            rows = [r for (r,) in s.execute(select(Prediction.input_data).where(Prediction.created_at >= since)).all() if r]
        source = "database"
    result = compute_drift(ref, rows)
    result.update({"source": source, "days": days, "reference": {"n": ref["n"], "description": ref.get("source")},
                   "disclaimer": "PSI chỉ đo thay đổi phân phối đầu vào, không đo độ chính xác mô hình (cần nhãn vỡ nợ thật theo thời gian)."})
    return result
