"""
Tầng 2 — Statistical validation:
- Bootstrap CI cho chênh lệch AUC giữa 2 mô hình (paired, cùng tập test).
- DeLong test cho so sánh 2 ROC curve tương quan.
"""
import numpy as np
from sklearn.metrics import roc_auc_score


def bootstrap_auc_diff_ci(y_true, y_prob_a, y_prob_b, n_iter: int = 1000,
                           ci: float = 0.95, random_state: int = 42) -> dict:
    """
    Trả về khoảng tin cậy của (AUC_b - AUC_a) bằng bootstrap resampling trên tập test.
    Nếu khoảng tin cậy không chứa 0 -> chênh lệch có ý nghĩa thống kê.
    """
    rng = np.random.default_rng(random_state)
    y_true = np.asarray(y_true)
    n = len(y_true)
    diffs = []
    for _ in range(n_iter):
        idx = rng.choice(n, size=n, replace=True)
        if len(np.unique(y_true[idx])) < 2:
            continue
        auc_a = roc_auc_score(y_true[idx], np.asarray(y_prob_a)[idx])
        auc_b = roc_auc_score(y_true[idx], np.asarray(y_prob_b)[idx])
        diffs.append(auc_b - auc_a)

    diffs = np.array(diffs)
    alpha = (1 - ci) / 2
    lower, upper = np.quantile(diffs, [alpha, 1 - alpha])
    return {
        "mean_diff": float(diffs.mean()),
        "ci_lower": float(lower),
        "ci_upper": float(upper),
        "significant": bool(lower > 0 or upper < 0),
    }


def delong_test(y_true, y_prob_a, y_prob_b) -> dict:
    """
    Cài đặt tối giản DeLong test cho 2 ROC curve tương quan (cùng tập test).
    TODO: thay bằng implementation đầy đủ (vd. package `delong` hoặc tự cài đặt
    theo DeLong et al. 1988) trước khi đưa vào báo cáo chính thức.
    """
    raise NotImplementedError(
        "Cần cài đặt đầy đủ DeLong test (xem DeLong et al., 1988) hoặc dùng "
        "bootstrap_auc_diff_ci() ở trên làm phương pháp thay thế."
    )
