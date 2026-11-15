"""
Load toàn bộ artifact (.joblib) MỘT LẦN khi FastAPI khởi động (qua lifespan trong
main.py), tránh việc mỗi request đều đọc lại file từ đĩa — khác với cách
st.cache_resource của Streamlit tự động lo việc này.
"""
import logging
import joblib
import hashlib
import json
import os
from pathlib import Path

from backend.config import (
    MODELS_PREPROCESSING_DIR, MODELS_CLUSTERING_DIR, MODELS_PREDICTION_DIR,
    ACTIVE_ALGORITHM, ACTIVE_MODEL_STRATEGY,
)

logger = logging.getLogger(__name__)


class ModelRegistry:
    """Singleton đơn giản giữ mọi artifact đã load trong bộ nhớ."""

    def __init__(self):
        self.preprocessor = None
        self.pca = None
        self.feature_medians = None  # dict median fit trên train, dùng cho add_derived_features()
        self.clustering = None
        self.segmenter = None  # V30: bộ xếp khách mới vào phân khúc (luồng v4), xem src/clustering/serving.py
        self.prediction_models = None  # dict segment -> model, hoặc 1 model duy nhất
        self.pipeline_run_id = None
        self.model_version = None
        self.calibrator = None
        self.loaded = False
        self.v4_active = False
        self.feature_columns = None
        self.model_metadata = None
        # Dữ liệu tham chiếu cho giải thích nâng cao (xem backend/services/explain_service.py)
        self.explain_reference = None
        self._explain_cache = {}

    def _load_v4(self):
        root = MODELS_PREPROCESSING_DIR.parent / "v4"
        manifest_path = root / "manifest.json"
        if not manifest_path.exists():
            raise RuntimeError("V4_ACTIVE=1 nhưng thiếu manifest.json của mô hình đã hiệu chỉnh")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("feature_version") != "v4-no-demographics-1":
            raise RuntimeError("Không khớp feature_version")
        for name, digest in manifest["files"].items():
            target = (root / name).resolve()
            if not target.is_relative_to(root.resolve()) or not target.is_file():
                raise RuntimeError("Đường dẫn artifact không hợp lệ")
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise RuntimeError("Artifact không khớp SHA-256: " + name)
        # joblib is pickle-backed: only load verified artifacts from trusted training directory.
        self.preprocessor = joblib.load(root / "preprocessor.joblib")
        self.feature_medians = joblib.load(root / "feature_medians.joblib")
        self.prediction_models = joblib.load(root / "active_model.joblib")
        self.calibrator = joblib.load(root / "calibrator.joblib")
        self.feature_columns = manifest["feature_columns"]
        self.model_metadata = manifest
        # explain_reference.json đã được kiểm SHA-256 ở vòng lặp trên nếu có trong manifest.
        ref_path = root / "explain_reference.json"
        self.explain_reference = (
            json.loads(ref_path.read_text(encoding="utf-8")) if ref_path.is_file() else None
        )
        self._explain_cache = {}
        seg_path = root / "segmenter.joblib"
        # Bộ xếp nhóm có tệp băm riêng (segmenter.sha256) để không phải sửa manifest của mô hình dự báo.
        # Thiếu tệp hoặc băm không khớp thì KHÔNG nạp: dự đoán vẫn chạy với segment = -1.
        self.segmenter = None
        sha_path = root / "segmenter.sha256"
        if seg_path.is_file() and sha_path.is_file():
            if hashlib.sha256(seg_path.read_bytes()).hexdigest() == sha_path.read_text(encoding="utf-8").strip():
                self.segmenter = joblib.load(seg_path)
            else:
                logger.warning("segmenter.joblib không khớp SHA-256, bỏ qua bộ xếp nhóm")
        self.model_version = manifest["model_version"]
        self.pipeline_run_id = None
        self.clustering = None
        self.pca = None
        self.v4_active = True
        self.loaded = True
        logger.info("V4 calibrated model loaded and SHA-256 verified")

    def load_all(self):
        if os.getenv("V4_ACTIVE", "0") == "1":
            return self._load_v4()
        try:
            self.preprocessor = joblib.load(MODELS_PREPROCESSING_DIR / "preprocessor.joblib")
            self.pca = joblib.load(MODELS_PREPROCESSING_DIR / "pca.joblib")
            self.feature_medians = joblib.load(MODELS_PREPROCESSING_DIR / "feature_medians.joblib")
            self.clustering = joblib.load(MODELS_CLUSTERING_DIR / "clustering.joblib")

            algo_dir = MODELS_PREDICTION_DIR / ACTIVE_ALGORITHM
            if ACTIVE_MODEL_STRATEGY == "segmented":
                seg_dir = algo_dir / "segmented"
                self.prediction_models = {
                    int(p.stem.split("_")[-1]): joblib.load(p)
                    for p in sorted(seg_dir.glob("segment_*.joblib"))
                }
            else:
                filename = f"{ACTIVE_MODEL_STRATEGY}.joblib"  # model1_baseline.joblib | model2_segment.joblib
                self.prediction_models = joblib.load(algo_dir / filename)

            # Legacy artifacts are not calibrated. Metadata may exist in manifest.
            import json
            manifest = MODELS_PREPROCESSING_DIR.parent / 'manifest.json'
            if manifest.exists():
                try:
                    meta = json.loads(manifest.read_text(encoding='utf-8'))
                    self.pipeline_run_id = meta.get('pipeline_run_id')
                    self.model_version = meta.get('model_version')
                except (ValueError, OSError):
                    logger.warning('Invalid model manifest; traceability metadata unavailable')
            self.loaded = True
            logger.info("Đã load toàn bộ model artifacts (algorithm=%s, strategy=%s).",
                        ACTIVE_ALGORITHM, ACTIVE_MODEL_STRATEGY)
        except FileNotFoundError as e:
            logger.warning(
                "Chưa tìm thấy model artifact (%s). Hãy chạy `python main.py` để huấn "
                "luyện và lưu model trước khi khởi động backend.", e
            )
            self.loaded = False


registry = ModelRegistry()
