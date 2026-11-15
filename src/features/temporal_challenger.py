"""Experimental recency features. All columns are drawn from historical UCI input.
No identity/protected attributes, applicant context, or target leakage.
Month 1 is the most recent, month 6 the oldest. Never pre-assign SHAP weights.
"""
import numpy as np
import pandas as pd

EXTRA_TEMPORAL_COLS = [
    "PAY_RECENT_3_AVG", "PAY_OLD_3_AVG", "PAY_RECENCY_GAP",
    "RECENT_DELAY_COUNT", "RECENT_BILL_UTIL_AVG", "RECENT_PAYMENT_TOTAL",
]

def add_temporal_features(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    recent = [f"PAY_{i}" for i in range(1, 4)]
    older = [f"PAY_{i}" for i in range(4, 7)]
    out["PAY_RECENT_3_AVG"] = out[recent].mean(axis=1)
    out["PAY_OLD_3_AVG"] = out[older].mean(axis=1)
    out["PAY_RECENCY_GAP"] = out["PAY_RECENT_3_AVG"] - out["PAY_OLD_3_AVG"]
    out["RECENT_DELAY_COUNT"] = (out[recent] > 0).sum(axis=1)
    out["RECENT_BILL_UTIL_AVG"] = out[[f"UTIL_RATIO_{i}" for i in range(1,4)]].mean(axis=1)
    out["RECENT_PAYMENT_TOTAL"] = out[[f"PAY_AMT{i}" for i in range(1,4)]].sum(axis=1)
    return out
