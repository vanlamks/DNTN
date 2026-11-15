"""Theo dõi trôi dữ liệu (data drift) bằng PSI – Population Stability Index.

PSI = Σ (a_i − e_i) · ln(a_i / e_i), với e_i là tỷ lệ mẫu tham chiếu (dữ liệu huấn luyện) và a_i là tỷ lệ
mẫu mới trong cùng khoảng chia. Ngưỡng thông dụng: < 0,10 ổn định; 0,10–0,25 cần chú ý; > 0,25 trôi đáng kể.

Giới hạn (cần nói rõ trong báo cáo): PSI chỉ đo thay đổi PHÂN PHỐI ĐẦU VÀO/ĐIỂM, KHÔNG đo độ chính xác của mô hình.
Muốn biết AUC có giảm không phải có nhãn vỡ nợ thật của khách mới (chỉ có sau nhiều tháng).
"""
from __future__ import annotations

import math

import numpy as np

PSI_WARN = 0.10
PSI_ALERT = 0.25
MIN_N = 100          # dưới ngưỡng này PSI nhiễu nhiều, chỉ hiển thị kèm cảnh báo cỡ mẫu
EPS = 1e-4           # tránh ln(0) khi một khoảng trống

# Biến trạng thái trả nợ rời rạc: chia theo ngữ nghĩa thay vì phân vị (đa số bằng 0 hoặc −1).
PAY_EDGES = [-math.inf, 0, 1, 2, math.inf]    # (−∞,0], (0,1], (1,2], (2,∞)
QUANTILE_FEATURES = ["LIMIT_BAL", "AGE", "BILL_AMT1", "BILL_AMT2", "PAY_AMT1", "PAY_AMT2"]
PAY_FEATURES = ["PAY_1", "PAY_2", "PAY_3"]
FEATURES = PAY_FEATURES + QUANTILE_FEATURES
N_QUANTILE_BINS = 5


def _edges_to_json(edges):
    return [None if math.isinf(e) and e < 0 else ("inf" if math.isinf(e) else float(e)) for e in edges]


def _edges_from_json(edges):
    out = []
    for i, e in enumerate(edges):
        out.append(-math.inf if e is None else math.inf if e == "inf" else float(e))
    return out


def _proportions(values, edges):
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    if len(v) == 0:
        return [0.0] * (len(edges) - 1), 0
    # bin i = (edges[i], edges[i+1]]; giá trị nhỏ nhất rơi vào bin đầu vì edges[0] = −∞
    idx = np.clip(np.searchsorted(np.asarray(edges), v, side="left") - 1, 0, len(edges) - 2)
    counts = np.bincount(idx, minlength=len(edges) - 1)
    return (counts / len(v)).tolist(), int(len(v))


def quantile_edges(values, n_bins=N_QUANTILE_BINS):
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    qs = np.unique(np.quantile(v, np.linspace(0, 1, n_bins + 1)[1:-1]))
    return [-math.inf, *[float(q) for q in qs], math.inf]


def psi(expected, actual) -> float:
    e = np.clip(np.asarray(expected, dtype=float), EPS, None)
    a = np.clip(np.asarray(actual, dtype=float), EPS, None)
    return float(np.sum((a - e) * np.log(a / e)))


def level(value: float) -> str:
    return "alert" if value >= PSI_ALERT else "warn" if value >= PSI_WARN else "ok"


def build_reference(df, pd_scores=None) -> dict:
    """Từ DataFrame huấn luyện (cột UCI, đã đổi PAY_0→PAY_1) dựng tham chiếu: cạnh chia + tỷ lệ mong đợi."""
    ref = {"n": int(len(df)), "features": {}}
    for f in FEATURES:
        if f not in df.columns:
            continue
        edges = PAY_EDGES if f in PAY_FEATURES else quantile_edges(df[f])
        props, _ = _proportions(df[f], edges)
        ref["features"][f] = {"edges": _edges_to_json(edges), "expected": props}
    if pd_scores is not None:
        edges = quantile_edges(pd_scores)
        props, _ = _proportions(pd_scores, edges)
        ref["features"]["PD"] = {"edges": _edges_to_json(edges), "expected": props}
    return ref


def compute_drift(reference: dict, rows: list[dict], pd_values=None) -> dict:
    """So sánh `rows` (danh sách dict đầu vào, khoá UCI) với tham chiếu. Trả PSI + mức cảnh báo từng biến."""
    n = len(rows)
    items = []
    for f, spec in reference["features"].items():
        if f == "PD":
            vals = [] if pd_values is None else list(pd_values)
        else:
            vals = [r.get(f, r.get("PAY_0") if f == "PAY_1" else None) for r in rows]
            vals = [x for x in vals if x is not None]
        edges = _edges_from_json(spec["edges"])
        props, m = _proportions(vals, edges)
        if m == 0:
            continue
        value = psi(spec["expected"], props)
        items.append({"feature": f, "psi": round(value, 4), "level": level(value), "n": m,
                      "bins": [{"expected": round(e, 4), "actual": round(a, 4)} for e, a in zip(spec["expected"], props)]})
    items.sort(key=lambda x: x["psi"], reverse=True)
    worst = max((i["psi"] for i in items), default=0.0)
    return {"n": n, "items": items, "max_psi": round(worst, 4), "overall": level(worst) if items else "ok",
            "small_sample": n < MIN_N, "thresholds": {"warn": PSI_WARN, "alert": PSI_ALERT, "min_n": MIN_N}}


def synthetic_shift(df, seed=7, n=500):
    """Lô mô phỏng để minh hoạ: khách hạn mức thấp hơn, trả nợ tệ hơn, hoá đơn lớn hơn (KHÔNG phải dữ liệu thật)."""
    rng = np.random.default_rng(seed)
    s = df.sample(n=n, replace=True, random_state=seed).copy()
    s["LIMIT_BAL"] = (s["LIMIT_BAL"] * rng.uniform(0.45, 0.8, n)).round(-3)
    s["AGE"] = np.clip(s["AGE"] + rng.integers(-3, 9, n), 21, 75)
    for c in PAY_FEATURES:
        s[c] = np.clip(s[c] + rng.choice([0, 0, 1, 1, 2], n), -2, 8)
    for c in ("BILL_AMT1", "BILL_AMT2"):
        s[c] = (s[c] * rng.uniform(1.1, 1.8, n)).round(0)
    return s
