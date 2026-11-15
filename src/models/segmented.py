"""
Model 3 — Segmented: huấn luyện RIÊNG một mô hình cho mỗi phân khúc
(chuyên biệt hoá triệt để, đánh đổi với cỡ mẫu nhỏ hơn mỗi nhóm).
"""
from src.models.factory import build_model


def train_segmented_models(X_train_proc, y_train, segment_labels, algorithm: str, random_state: int) -> dict:
    """Trả về dict {segment_id: fitted_model}."""
    models = {}
    for seg in sorted(set(segment_labels)):
        mask = segment_labels == seg
        X_seg, y_seg = X_train_proc.loc[mask], y_train.loc[mask]
        n_pos = max((y_seg == 1).sum(), 1)
        spw = (y_seg == 0).sum() / n_pos
        model = build_model(algorithm, scale_pos_weight=spw, random_state=random_state)
        model.fit(X_seg, y_seg)
        models[seg] = model
    return models


def predict_segmented(models: dict, X_test_proc, segment_labels):
    """Ghép dự đoán của các model theo đúng segment của từng khách hàng trong X_test_proc."""
    import pandas as pd
    y_prob = pd.Series(index=X_test_proc.index, dtype=float)
    for seg, model in models.items():
        mask = segment_labels == seg
        idx = X_test_proc.index[mask]
        if len(idx) == 0:
            continue
        y_prob.loc[idx] = model.predict_proba(X_test_proc.loc[idx])[:, 1]
    return y_prob
