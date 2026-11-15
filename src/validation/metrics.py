"""Bộ độ đo đánh giá mô hình phân loại nhị phân (Tầng 1 — Internal validation)."""
import numpy as np
from sklearn.metrics import (
    roc_auc_score, roc_curve, precision_score, recall_score, f1_score,
    average_precision_score,
)


def ks_statistic(y_true, y_prob) -> float:
    """KS-statistic = max(TPR - FPR) trên toàn bộ ngưỡng của đường ROC."""
    fpr, tpr, _ = roc_curve(y_true, y_prob)
    return float(np.max(tpr - fpr))


def evaluate_model(y_true, y_prob, threshold: float = 0.5) -> dict:
    y_pred = (y_prob >= threshold).astype(int)
    return {
        "AUC_ROC": roc_auc_score(y_true, y_prob),
        "PR_AUC": average_precision_score(y_true, y_prob),
        "Precision": precision_score(y_true, y_pred, zero_division=0),
        "Recall": recall_score(y_true, y_pred, zero_division=0),
        "F1": f1_score(y_true, y_pred, zero_division=0),
        "KS_statistic": ks_statistic(y_true, y_prob),
    }
