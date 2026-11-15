"""Probability calibration / risk table helpers for follow-up retraining.
Never fit calibrators on test split. PD calibration is separate from ROC ranking.
"""
import numpy as np
from sklearn.metrics import brier_score_loss, roc_auc_score

RISK_EDGES = np.array([0, .05, .10, .20, .40, 1.0000001])

def risk_levels(pd):
    p = np.asarray(pd, dtype=float)
    if np.any(~np.isfinite(p)) or np.any((p<0)|(p>1)):
        raise ValueError('PD must be finite and in [0, 1]')
    return np.searchsorted(RISK_EDGES[1:-1], p, side='right') + 1

def expected_calibration_error(y_true, pd, bins=10):
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(pd, dtype=float)
    if len(y)!=len(p) or not len(p):
        raise ValueError('Unequal lengths or empty input')
    result=0.0
    b = np.minimum((p*bins).astype(int), bins-1)
    for i in range(bins):
        mask = b==i
        if mask.any():
            result += mask.mean()*abs(p[mask].mean()-y[mask].mean())
    return float(result)

def calibration_report(y_true, pd):
    y=np.asarray(y_true, dtype=int)
    p=np.asarray(pd,dtype=float)
    risk=risk_levels(p)
    by_level=[]
    for level in range(1,6):
        mask=risk==level
        by_level.append({'level':level,'n':int(mask.sum()),
            'pct':float(mask.mean()),'observed_rate':float(y[mask].mean()) if mask.any() else None})
    return {'brier':float(brier_score_loss(y,p)),
            'ece':expected_calibration_error(y,p),
            'mean_pd':float(p.mean()),'observed_rate':float(y.mean()),
            'auc':float(roc_auc_score(y,p)), 'levels':by_level}
