"""
Feature engineering theo Pipeline v2 (Stage 0.2):
UTIL_RATIO_i, AVG_UTIL_RATIO, PAY_RATIO_i, DELAY_MONTHS, MAX_DELAY,
BILL_TREND, PAY_AMT_TREND.

Mọi tham số impute (median...) chỉ được fit trên tập train rồi áp dụng cho test.
"""
import numpy as np
import pandas as pd
from src.config import PAY_COLS, BILL_AMT_COLS, PAY_AMT_COLS


def add_derived_features(df: pd.DataFrame, medians: dict | None = None):
    """
    Nếu medians=None: coi df là tập TRAIN -> tự tính median rồi trả về kèm dict medians
    để dùng lại (transform) cho tập TEST.
    Nếu medians được truyền vào: coi df là tập TEST -> dùng đúng medians đó.
    """
    df = df.copy()
    fit_mode = medians is None
    medians = {} if fit_mode else dict(medians)

    # --- Utilization ratio = BILL_AMT_i / LIMIT_BAL ---
    util_cols = []
    for i, col in enumerate(BILL_AMT_COLS, start=1):
        ratio_col = f"UTIL_RATIO_{i}"
        df[ratio_col] = df[col] / df["LIMIT_BAL"].replace(0, np.nan)
        util_cols.append(ratio_col)
    df["AVG_UTIL_RATIO"] = df[util_cols].mean(axis=1)

    # --- Pay ratio = PAY_AMT_i / BILL_AMT_(i+1), xử lý chia 0 ---
    # QUYẾT ĐỊNH ĐÃ CHỐT (ghi vào báo cáo Chương 2/3):
    # Chỉ tạo PAY_RATIO_1..PAY_RATIO_5 (i=1..5), KHÔNG tạo PAY_RATIO_6, vì công
    # thức PAY_AMT_i / BILL_AMT_(i+1) đòi hỏi BILL_AMT7 — không tồn tại trong bộ
    # dữ liệu (chỉ có BILL_AMT1..6, 6 tháng lịch sử). Đây là giới hạn khách quan
    # của công thức trong Pipeline_v2, không phải thiếu sót khi cài đặt.
    for i in range(1, 6):
        ratio_col = f"PAY_RATIO_{i}"
        denom = df[f"BILL_AMT{i + 1}"].replace(0, np.nan)
        df[ratio_col] = df[f"PAY_AMT{i}"] / denom
        util_cols.append(ratio_col)

    # --- Delay behaviour ---
    df["DELAY_MONTHS"] = (df[PAY_COLS] > 0).sum(axis=1)
    df["MAX_DELAY"] = df[PAY_COLS].max(axis=1)

    # --- Trend (slope hồi quy tuyến tính đơn giản theo thời gian) ---
    x = np.arange(6)

    def _slope(row_values):
        if np.all(pd.isna(row_values)):
            return np.nan
        return np.polyfit(x, row_values, 1)[0]

    df["BILL_TREND"] = df[BILL_AMT_COLS].apply(_slope, axis=1)
    df["PAY_AMT_TREND"] = df[PAY_AMT_COLS].apply(_slope, axis=1)

    # --- Impute NaN (từ chia 0) bằng median của TRAIN ---
    impute_cols = util_cols + ["BILL_TREND", "PAY_AMT_TREND"]
    for col in impute_cols:
        if fit_mode:
            medians[col] = df[col].median()
        df[col] = df[col].fillna(medians[col])

    return (df, medians) if fit_mode else df
