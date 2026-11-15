"""
ColumnTransformer: One-Hot Encoding (biến định danh) + StandardScaler (biến định lượng).
QUAN TRỌNG: chỉ fit() trên tập train, sau đó transform() cho cả train/test.
"""
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from src.config import CATEGORICAL_COLS, TARGET_COL


def build_preprocessor(numerical_cols: list[str]) -> ColumnTransformer:
    transformers = [("num", StandardScaler(), numerical_cols)]
    if CATEGORICAL_COLS:
        transformers.insert(0, ("cat", OneHotEncoder(drop="if_binary", handle_unknown="ignore"), CATEGORICAL_COLS))
    return ColumnTransformer(transformers=transformers)


def fit_transform_preprocessor(preprocessor: ColumnTransformer, X_train: pd.DataFrame):
    X_train_proc = preprocessor.fit_transform(X_train)
    feature_names = preprocessor.get_feature_names_out()
    return pd.DataFrame(X_train_proc, columns=feature_names, index=X_train.index), feature_names


def transform_preprocessor(preprocessor: ColumnTransformer, X: pd.DataFrame, feature_names):
    X_proc = preprocessor.transform(X)
    return pd.DataFrame(X_proc, columns=feature_names, index=X.index)


def get_numerical_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in CATEGORICAL_COLS + [TARGET_COL]]
