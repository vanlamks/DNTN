"""Tiện ích liên quan tới xác suất vỡ nợ (PD) đầu ra từ model."""
import numpy as np


def clip_probability(pd_value: float, eps: float = 1e-6) -> float:
    """Tránh log(0) / chia 0 khi PD = 0 hoặc 1 tuyệt đối."""
    return float(np.clip(pd_value, eps, 1 - eps))
