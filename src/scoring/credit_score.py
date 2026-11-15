"""
Chuyển đổi PD -> Credit Score theo công thức PDO (Points to Double the Odds)
và phân loại 5 mức độ rủi ro tín dụng. Xem Pipeline_v2, mục 6.1-6.2.
"""
import math
from src.config import PDO_BASE_SCORE, PDO_BASE_ODDS, PDO_POINTS, RISK_LEVEL_THRESHOLDS
from src.scoring.probability import clip_probability


def pd_to_score(pd_value: float,
                 base_score: int = PDO_BASE_SCORE,
                 base_odds: int = PDO_BASE_ODDS,
                 pdo: int = PDO_POINTS) -> float:
    pd_value = clip_probability(pd_value)
    factor = pdo / math.log(2)
    offset = base_score - factor * math.log(base_odds)
    odds = (1 - pd_value) / pd_value
    return offset + factor * math.log(odds)


def pd_to_risk_level(pd_value: float) -> dict:
    for lower, upper, level, label in RISK_LEVEL_THRESHOLDS:
        if lower <= pd_value < upper:
            return {"level": level, "label": label}
    return {"level": RISK_LEVEL_THRESHOLDS[-1][2], "label": RISK_LEVEL_THRESHOLDS[-1][3]}


def odds_factor() -> float | None:
    """Hệ số nhân odds: ưu tiên PD_TARGET_BASE_RATE (prior shift), không thì PD_ODDS_FACTOR; <=0 hoặc 1 = tắt."""
    from src.config import PD_TARGET_BASE_RATE, PD_UCI_BASE_RATE, PD_ODDS_FACTOR
    if PD_TARGET_BASE_RATE:
        t, u = PD_TARGET_BASE_RATE, PD_UCI_BASE_RATE
        return (t / (1 - t)) / (u / (1 - u))
    return PD_ODDS_FACTOR if PD_ODDS_FACTOR and PD_ODDS_FACTOR != 1 else None


def adjust_pd(pd_value):
    """PD gốc (UCI) -> PD đã điều chỉnh mặt bằng. Nhận số hoặc mảng numpy."""
    import numpy as np
    k = odds_factor()
    p = np.asarray(pd_value, dtype=float)
    if k is None:
        return p if p.ndim else float(p)
    p = np.clip(p, 1e-9, 1 - 1e-9)
    out = k * p / (1 - p)
    out = out / (1 + out)
    return out if out.ndim else float(out)
