"""
Factory tạo model theo tên thuật toán — dùng chung cho Model 1/2/3 (Stage 3).

QUY ƯỚC ĐẶT TÊN ARTIFACT (áp dụng thống nhất cho mọi thuật toán trong ALGORITHMS,
xem models/prediction/<algo>/ trong cây thư mục dự án):
    models/prediction/<algo>/model1_baseline.joblib
    models/prediction/<algo>/model2_segment.joblib
    models/prediction/<algo>/segmented/segment_{0,1,2}.joblib
"""
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from src.config import RANDOM_STATE


def build_model(algorithm: str, scale_pos_weight: float = 1.0, random_state: int = RANDOM_STATE):
    if algorithm == "logistic_regression":
        return LogisticRegression(max_iter=2000, class_weight=None, random_state=random_state)
    if algorithm == "random_forest":
        return RandomForestClassifier(
            n_estimators=300, max_depth=8, min_samples_leaf=20,
            class_weight=None, random_state=random_state, n_jobs=-1,
        )
    if algorithm == "xgboost":
        # Import lazy (chỉ khi thực sự dùng xgboost) — tránh việc cả pipeline
        # không chạy được chỉ vì máy chưa cài được xgboost (vd. Python 32-bit
        # không có wheel sẵn). Nếu chưa cần xgboost, dùng --algorithms để bỏ qua.
        try:
            from xgboost import XGBClassifier
        except ImportError as e:
            raise ImportError(
                "Chưa cài được xgboost trên môi trường này (thường gặp trên "
                "Python 32-bit — xgboost không có wheel 32-bit). Cách khắc phục: "
                "(1) cài Python 64-bit rồi tạo lại venv, hoặc "
                "(2) tạm bỏ qua xgboost: python main.py --algorithms "
                "logistic_regression random_forest lightgbm"
            ) from e
        return XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.08,
            subsample=0.8, colsample_bytree=0.8,
            scale_pos_weight=scale_pos_weight, eval_metric="logloss",
            random_state=random_state, n_jobs=-1,
        )
    if algorithm == "lightgbm":
        try:
            from lightgbm import LGBMClassifier
        except ImportError as e:
            raise ImportError(
                "Chưa cài được lightgbm trên môi trường này (thường gặp trên "
                "Python 32-bit — lightgbm không có wheel 32-bit). Cách khắc phục: "
                "(1) cài Python 64-bit rồi tạo lại venv, hoặc "
                "(2) tạm bỏ qua lightgbm: python main.py --algorithms "
                "logistic_regression random_forest xgboost"
            ) from e
        return LGBMClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.08,
            subsample=0.8, colsample_bytree=0.8,
            scale_pos_weight=scale_pos_weight, random_state=random_state,
            n_jobs=-1, verbose=-1,
        )
    raise ValueError(
        f"Thuật toán không hỗ trợ: {algorithm}. "
        f"Chỉ hỗ trợ đúng 4 thuật toán trong config.ALGORITHMS "
        f"(xgboost, logistic_regression, random_forest, lightgbm) — "
        f"đã bỏ neural_network để khớp đúng thiết kế đề tài."
    )
