"""
Model 2 — Baseline + Segment: 1 mô hình / toàn bộ train, có thêm cột SEGMENT
(feature) để kiểm tra xem thông tin phân khúc có ích khi giữ nguyên cỡ mẫu lớn không.
"""
import pandas as pd
from src.models.factory import build_model


def add_segment_feature(X_proc: pd.DataFrame, segment_labels) -> pd.DataFrame:
    X_out = X_proc.copy()
    X_out["SEGMENT"] = segment_labels
    return X_out


def train_baseline_segment(X_train_proc_with_segment, y_train, algorithm: str, random_state: int):
    spw = (y_train == 0).sum() / max((y_train == 1).sum(), 1)
    model = build_model(algorithm, scale_pos_weight=spw, random_state=random_state)
    model.fit(X_train_proc_with_segment, y_train)
    return model
