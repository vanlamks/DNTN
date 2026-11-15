"""Model 1 — Baseline: 1 mô hình / toàn bộ train, KHÔNG dùng thông tin phân khúc."""
from src.models.factory import build_model


def train_baseline(X_train_proc, y_train, algorithm: str, random_state: int):
    spw = (y_train == 0).sum() / max((y_train == 1).sum(), 1)
    model = build_model(algorithm, scale_pos_weight=spw, random_state=random_state)
    model.fit(X_train_proc, y_train)
    return model
