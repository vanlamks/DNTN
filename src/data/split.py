"""Chia train/test stratified theo nhãn DEFAULT, tránh data leakage."""
import pandas as pd
from sklearn.model_selection import train_test_split
from src.config import TARGET_COL, TEST_SIZE


def split_train_test(df: pd.DataFrame, random_state: int, test_size: float = TEST_SIZE):
    X = df.drop(columns=[TARGET_COL])
    y = df[TARGET_COL].astype(int)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state, stratify=y
    )
    return X_train, X_test, y_train, y_test
