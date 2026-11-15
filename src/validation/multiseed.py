"""
Tầng 3 — Stability validation (thay cho External/Temporal, xem Pipeline_v2 mục 5.3).

Lặp lại toàn bộ Stage 0 -> Stage 3 với nhiều random_state khác nhau.
NGUYÊN TẮC PAIRED BẮT BUỘC: trong mỗi lần lặp, Model 1/2/3 phải dùng chung đúng
một train/test split của seed đó — không trộn seed giữa các mô hình khi so sánh.
"""
import pandas as pd
from src.config import STABILITY_SEEDS


def run_multiseed(run_single_seed_fn, seeds: list[int] = STABILITY_SEEDS) -> pd.DataFrame:
    """
    run_single_seed_fn(seed:int) -> dict các metric (vd. {"model": "Model1_XGB",
    "AUC_ROC": 0.77, "F1": 0.53, ...}) cho MỘT seed. Hàm này ở tầng gọi (notebook /
    main.py) sẽ tự chạy toàn bộ Stage 0->3 cho từng seed rồi trả kết quả về đây.
    """
    records = []
    for seed in seeds:
        result = run_single_seed_fn(seed)
        result["seed"] = seed
        records.append(result)
    return pd.DataFrame(records)


def summarize_stability(results_df: pd.DataFrame, group_col: str = "model") -> pd.DataFrame:
    """Tính Mean ± Std của các metric qua nhiều seed, nhóm theo model."""
    numeric_cols = results_df.select_dtypes(include="number").columns.drop("seed", errors="ignore")
    return results_df.groupby(group_col)[numeric_cols].agg(["mean", "std"])
