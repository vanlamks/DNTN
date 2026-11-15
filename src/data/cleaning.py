"""Làm sạch mã lạ của EDUCATION và MARRIAGE."""
import pandas as pd


def clean_categorical_codes(df: pd.DataFrame) -> pd.DataFrame:
    """
    EDUCATION: 0, 5, 6 không được định nghĩa trong codebook -> gộp vào nhóm "Khác" (4).
    MARRIAGE: 0 không được định nghĩa -> gộp vào nhóm "Khác" (3).
    """
    df = df.copy()
    df["EDUCATION"] = df["EDUCATION"].replace({0: 4, 5: 4, 6: 4})
    df["MARRIAGE"] = df["MARRIAGE"].replace({0: 3})
    return df
