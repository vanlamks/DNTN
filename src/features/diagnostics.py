"""
Kiểm tra đa cộng tuyến (VIF) — bằng chứng định lượng cho giả thuyết H1 ở Stage 1
(PCA giúp giảm ảnh hưởng đa cộng tuyến giữa BILL_AMT/PAY_AMT).
"""
import pandas as pd
from statsmodels.stats.outliers_influence import variance_inflation_factor


def compute_vif(X_train_proc: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Tính VIF cho các cột chỉ định trên tập train đã chuẩn hoá."""
    values = X_train_proc[columns].values
    vif_data = pd.DataFrame({
        "feature": columns,
        "VIF": [variance_inflation_factor(values, i) for i in range(len(columns))],
    }).sort_values("VIF", ascending=False)
    return vif_data
