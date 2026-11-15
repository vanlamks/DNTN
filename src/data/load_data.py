"""Đọc dữ liệu thô UCI Default of Credit Card Clients."""
import pandas as pd
from src.config import RAW_DATA_PATH


def load_raw_data(path=RAW_DATA_PATH) -> pd.DataFrame:
    """
    Đọc file dt.xlsx. Dòng đầu là ID gốc từ UCI nên header thực sự ở dòng 2 (header=1).
    """
    df = pd.read_excel(path, sheet_name=0, header=1)
    df = df.rename(columns={"default payment next month": "DEFAULT", "PAY_0": "PAY_1"})
    if "ID" in df.columns:
        df = df.drop(columns=["ID"])
    df.columns = [c.strip() for c in df.columns]
    return df
