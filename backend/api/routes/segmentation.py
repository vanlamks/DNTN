import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select

from src.config import OUTPUTS_DIR
from src.persistence.db import is_db_configured, session_scope
from src.persistence.schema import SegmentProfile, SegmentationReport

from backend.api.dependencies import require_permission

# Số liệu phân khúc/thí nghiệm mô hình chỉ cho người có quyền xem so sánh mô hình (khớp trang /segmentation ở frontend)
router = APIRouter(prefix="/api/v1/segments", tags=["Segmentation"],
                   dependencies=[Depends(require_permission("ANALYTICS_VIEW"))])
REPORT_FILE = OUTPUTS_DIR / "segmentation" / "pca_vs_raw.json"


def _load_report() -> tuple[dict | None, str]:
    """Báo cáo mới nhất: ưu tiên PostgreSQL, không có/lỗi thì đọc file JSON do script tạo."""
    if is_db_configured():
        try:
            with session_scope() as db:
                row = db.execute(select(SegmentationReport).order_by(desc(SegmentationReport.id)).limit(1)).scalar_one_or_none()
                if row:
                    return row.payload, "postgresql"
        except Exception:
            pass
    if REPORT_FILE.exists():
        return json.loads(REPORT_FILE.read_text(encoding="utf-8")), "file"
    return None, "none"


@router.get("")
def get_segments():
    # Ưu tiên báo cáo phân khúc mới nhất (khớp số cụm hiện hành); segment_profiles cũ trong CSDL có thể còn k = 3.
    report, source = _load_report()
    if report:  # tên mô tả tự động từ hồ sơ thật của cụm (cần người nghiệp vụ xác nhận)
        from backend.services.segment_labels import label_clusters
        clusters = report["spaces"]["pca"]["clusters"]
        labels = label_clusters(clusters)
        return {"source": f"segmentation_report:{source}", "label_note": "Tên mô tả tự động từ dữ liệu, chưa được người nghiệp vụ xác nhận.",
                "segments": [{"id": c["id"], "name": labels[c["id"]]["name"], "description": labels[c["id"]]["description"],
                              "rank": labels[c["id"]]["rank"], "default_rate": c["default_rate"], "n_customers": c["n"]}
                             for c in sorted(clusters, key=lambda c: labels[c["id"]]["rank"])]}
    if is_db_configured():
        try:
            with session_scope() as db:
                rows = db.execute(select(SegmentProfile).order_by(SegmentProfile.id)).scalars().all()
                if rows:
                    return {"source": "segment_profiles", "segments": [
                        {"id": r.segment, "name": r.label or f"Phân khúc {r.segment}",
                         "default_rate": r.default_rate, "n_customers": r.n_customers} for r in rows]}
        except Exception:
            pass
    from src.config import N_CLUSTERS
    return {"source": "none", "segments": [
        {"id": i, "name": f"Phân khúc {i} (chưa có hồ sơ mô tả được xác nhận)", "default_rate": None} for i in range(N_CLUSTERS)]}


@router.get("/analysis")
def segment_analysis():
    """So sánh phân cụm trong không gian PCA và không PCA."""
    report, source = _load_report()
    if report is None:
        raise HTTPException(status_code=404, detail="Chưa có báo cáo. Chạy: python scripts/build_segmentation_report.py --save-db")
    return {**report, "source": source}


PRED_FILE = OUTPUTS_DIR / "pca_prediction" / "results.json"


@router.get("/pca-prediction")
def pca_prediction():
    """Thí nghiệm PCA ở bước DỰ BÁO: không gian gốc vs PCA (AUC, KS, thời gian), nhiều seed."""
    if not PRED_FILE.exists():
        raise HTTPException(status_code=404, detail="Chưa có kết quả. Chạy: python scripts/pca_prediction_experiment.py")
    return json.loads(PRED_FILE.read_text(encoding="utf-8"))


def _result_file(folder: str, script: str):
    f = OUTPUTS_DIR / folder / "results.json"
    if not f.exists():
        raise HTTPException(status_code=404, detail=f"Chưa có kết quả. Chạy: python scripts/{script}")
    return json.loads(f.read_text(encoding="utf-8"))


@router.get("/pca-deep")
def pca_deep():
    """PCA đi sâu: đường cong theo số thành phần, PCA theo khối, ghép đặc trưng, PLS, phương sai vs sức dự báo, độ ổn định."""
    return _result_file("pca_deep", "pca_deep_experiment.py")


@router.get("/rigorous-evaluation")
def rigorous_evaluation():
    """Repeated CV + kiểm định thống kê, chi phí quyết định, hiệu chỉnh, phân tích lỗi."""
    return _result_file("rigorous", "rigorous_evaluation.py")
