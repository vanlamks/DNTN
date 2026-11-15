"""
Cấu hình tập trung cho toàn bộ pipeline ML.
Mọi stage (notebooks/ và src/) đều nên import từ đây thay vì hard-code lại.
"""
from pathlib import Path

# ---------------------------------------------------------------------------
# Đường dẫn thư mục (tính tương đối theo root của project)
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent

DATA_RAW_DIR = ROOT_DIR / "data" / "raw"
DATA_PROCESSED_DIR = ROOT_DIR / "data" / "processed"
RAW_DATA_PATH = DATA_RAW_DIR / "dt.xlsx"

OUTPUTS_DIR = ROOT_DIR / "outputs"
MODELS_DIR = ROOT_DIR / "models"

MODELS_PREPROCESSING_DIR = MODELS_DIR / "preprocessing"
MODELS_CLUSTERING_DIR = MODELS_DIR / "clustering"
MODELS_PREDICTION_DIR = MODELS_DIR / "prediction"

# ---------------------------------------------------------------------------
# Random seeds — dùng cho Stage 4, Tầng 3 (Stability / multi-seed validation)
# ---------------------------------------------------------------------------
RANDOM_STATE = 42
STABILITY_SEEDS = [42, 7, 123, 2024, 99]

# ---------------------------------------------------------------------------
# Cột dữ liệu
# ---------------------------------------------------------------------------
TARGET_COL = "DEFAULT"
CATEGORICAL_COLS = ["SEX", "EDUCATION", "MARRIAGE"]
PAY_COLS = [f"PAY_{i}" for i in range(1, 7)]
BILL_AMT_COLS = [f"BILL_AMT{i}" for i in range(1, 7)]
PAY_AMT_COLS = [f"PAY_AMT{i}" for i in range(1, 7)]

# ---------------------------------------------------------------------------
# Train / test split
# ---------------------------------------------------------------------------
TEST_SIZE = 0.2

# ---------------------------------------------------------------------------
# PCA
# ---------------------------------------------------------------------------
PCA_VARIANCE_THRESHOLD = 0.90  # giữ lại >= 90% phương sai giải thích

# ---------------------------------------------------------------------------
# Clustering
# ---------------------------------------------------------------------------
# V30: k = 4 theo kết quả quét k = 2..8 (scripts/cluster_k_sweep.py): η² vỡ nợ gấp ~3 lần k = 3, vẫn ổn định (ARI 0,997),
# tách riêng nhóm trễ hạn kéo dài; k >= 5 sinh cụm gần rỗng. Lưu ý: artifact legacy models/clustering và segment_*.joblib
# (chỉ dùng khi V4_ACTIVE != 1) vẫn là k = 3; muốn dùng chiến lược 'segmented' phải chạy lại main.py.
N_CLUSTERS = 4
KMEANS_K_RANGE = range(2, 9)
CLUSTER_BOOTSTRAP_ITER = 20  # số lần bootstrap để tính ARI ổn định

# ---------------------------------------------------------------------------
# Models — danh sách thuật toán dùng cho Model 1/2/3 (Stage 3)
# ---------------------------------------------------------------------------
ALGORITHMS = ["xgboost", "logistic_regression", "random_forest", "lightgbm"]
PRIMARY_ALGORITHM = "xgboost"  # thuật toán chính, chạy đầu tiên để kiểm tra giả thuyết

# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
BOOTSTRAP_CI_ITER = 1000  # số lần bootstrap cho khoảng tin cậy AUC

# ---------------------------------------------------------------------------
# Credit score (PDO scaling)
# ---------------------------------------------------------------------------
PDO_BASE_SCORE = 600
PDO_BASE_ODDS = 50
PDO_POINTS = 20

# Hiệu chỉnh MẶT BẰNG PD (V19). UCI (Đài Loan 2005, ~22% vỡ nợ) cao hơn thực tế nên PD bị ước lượng cao.
# Nhân ODDS (PD/(1-PD)) với hệ số này rồi đổi lại PD: đơn điệu nên thứ hạng khách hàng và AUC KHÔNG đổi.
# 0.5 ≈ 40% -> 25%, 50% -> 33%; PD trung bình 22% -> ~12.4%. Đây là điều chỉnh theo yêu cầu, KHÔNG học từ dữ liệu thật.
# None = tắt (giữ PD gốc của UCI). Có thể đặt qua biến môi trường PD_ODDS_FACTOR hoặc PD_TARGET_BASE_RATE.
import os as _os
PD_UCI_BASE_RATE = 0.2212
PD_TARGET_BASE_RATE = float(_os.getenv("PD_TARGET_BASE_RATE")) if _os.getenv("PD_TARGET_BASE_RATE") else None
PD_ODDS_FACTOR = float(_os.getenv("PD_ODDS_FACTOR", "0.5"))

# Ngưỡng phân loại 5 mức độ rủi ro theo PD (xác suất vỡ nợ)
RISK_LEVEL_THRESHOLDS = [
    (0.00, 0.05, 1, "Rất thấp"),
    (0.05, 0.10, 2, "Thấp"),
    (0.10, 0.20, 3, "Trung bình"),
    (0.20, 0.40, 4, "Cao"),
    (0.40, 1.01, 5, "Rất cao"),
]

# ---------------------------------------------------------------------------
# SHAP
# ---------------------------------------------------------------------------
SHAP_SAMPLE_SIZE = 1500
SHAP_SEGMENT_SAMPLE_SIZE = 1000

for _dir in [
    DATA_PROCESSED_DIR,
    OUTPUTS_DIR,
    MODELS_PREPROCESSING_DIR,
    MODELS_CLUSTERING_DIR,
    MODELS_PREDICTION_DIR,
]:
    _dir.mkdir(parents=True, exist_ok=True)
