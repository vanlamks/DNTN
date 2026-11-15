"""
Xếp KHÁCH MỚI vào phân khúc khi chạy thật (hàm thuần, không phụ thuộc FastAPI/SQLAlchemy nên kiểm thử được).

Bộ xếp nhóm (models/v4/segmenter.joblib, tạo bởi scripts/train_segmenter.py) nhận cùng ma trận 35 đặc trưng đã chuẩn hoá
mà mô hình dự báo nhận (đầu ra của preprocessor.joblib), rồi PCA (>= 90% phương sai) và K-Means (k = 4).
Mã phân khúc được đánh lại theo tỷ lệ vỡ nợ tăng dần: 0 = thấp nhất ... k-1 = cao nhất.
Xác suất vỡ nợ vẫn lấy từ mô hình chung; phân khúc chỉ là thông tin đánh giá đi kèm (xem báo cáo, mục 8.7).
"""
from __future__ import annotations

import numpy as np


def assign_segments(seg: dict, X) -> np.ndarray:
    """X: ma trận (n, 35) đã chuẩn hoá (hàm tự cắt ±clip σ như lúc huấn luyện). Trả mã phân khúc theo thứ tự rủi ro tăng dần."""
    X = np.clip(np.asarray(X, dtype=float), -seg.get("clip", 5.0), seg.get("clip", 5.0))
    raw = seg["kmeans"].predict(seg["pca"].transform(X))
    return np.asarray(seg["id_map"])[raw]


def segment_info(seg: dict, segment_id: int) -> dict | None:
    for p in seg.get("profiles", []):
        if p["id"] == segment_id:
            return p
    return None
