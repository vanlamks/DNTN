"""Cấu hình backend FastAPI — đường dẫn tới models/ (dùng chung với ML pipeline)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
MODELS_DIR = ROOT_DIR / "models"

load_dotenv(ROOT_DIR / ".env")
# Bật/tắt việc lưu mỗi lần dự đoán vào PostgreSQL (DATABASE_URL đọc trong src/persistence/db.py)
SAVE_PREDICTIONS = os.getenv("SAVE_PREDICTIONS", "true").lower() == "true"

MODELS_PREPROCESSING_DIR = MODELS_DIR / "preprocessing"
MODELS_CLUSTERING_DIR = MODELS_DIR / "clustering"
MODELS_PREDICTION_DIR = MODELS_DIR / "prediction"

# Thuật toán / model dùng để serve inference — tuỳ theo kết luận Stage 3
ACTIVE_ALGORITHM = "xgboost"
# "model1_baseline" | "model2_segment" | "segmented"  — tuỳ theo kết luận Stage 3
ACTIVE_MODEL_STRATEGY = "segmented"

# CORS_ORIGINS trong .env / biến môi trường: các địa chỉ cách nhau bằng dấu phẩy.
# Mặc định chỉ cho Vite dev server (chạy trên máy). Khi triển khai, đặt thành địa chỉ Vercel.
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]