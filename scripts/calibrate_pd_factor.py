"""
Chọn hệ số odds k (PD_ODDS_FACTOR) CÓ CĂN CỨ thay vì đặt tay 0,425.

Bối cảnh: PD của model 1 hiệu chỉnh trên UCI (tỷ lệ vỡ nợ ~22,1%). Khi tổ chức dùng thật có tỷ lệ vỡ nợ khác, mặt bằng PD
phải dời:  odds_mới = k * odds_cũ,  PD_mới = k*odds/(1 + k*odds).   Có HAI cách chọn k hợp lệ:

  A) CÓ NHÃN của danh mục đích (khuyến nghị):  tìm k làm hợp lý cực đại (MLE) của hồi quy logistic 1 tham số
        logit P(vỡ nợ) = logit(PD_model) + ln k
     kèm khoảng tin cậy bootstrap 95% và so sánh Brier / log-loss / ECE tại k = 1, k hiện hành và k tìm được.
     Cách này CHỈ dời mặt bằng, giữ nguyên thứ hạng (AUC không đổi).

  B) CHỈ BIẾT tỷ lệ vỡ nợ đích (chưa có nhãn từng khách):  k = odds(đích) / odds(UCI)   (prior shift, Saerens 2002).
     Đây là công thức đã có sẵn trong code (PD_TARGET_BASE_RATE).  k = 0,425 tương ứng tỷ lệ đích ~10,8%.

Dữ liệu vào cho cách A: CSV có cột `pd` (PD của model 1, CHƯA điều chỉnh) và `y` (0/1 vỡ nợ quan sát).
Chạy:
  python scripts/calibrate_pd_factor.py --csv danh_muc.csv              # cách A
  python scripts/calibrate_pd_factor.py --target-rate 0.08              # cách B
  python scripts/calibrate_pd_factor.py --self-test                     # kiểm tra công cụ bằng dữ liệu mô phỏng
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

UCI_BASE_RATE = 0.2212


def logit(p):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return np.log(p / (1 - p))


def shift(p, k):
    z = logit(p) + np.log(k)
    return 1 / (1 + np.exp(-z))


def k_from_target_rate(target: float, source: float = UCI_BASE_RATE) -> float:
    return (target / (1 - target)) / (source / (1 - source))


def fit_k(pd_: np.ndarray, y: np.ndarray, iters: int = 60) -> float:
    """MLE của ln k trong logit P = logit(pd) + ln k (Newton, hàm lồi nên hội tụ)."""
    z0 = logit(pd_)
    b = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(z0 + b)))
        g = np.sum(y - p)
        h = -np.sum(p * (1 - p))
        if h == 0:
            break
        step = g / h
        b -= step
        if abs(step) < 1e-10:
            break
    return float(np.exp(b))


def metrics(p: np.ndarray, y: np.ndarray, bins: int = 10) -> dict:
    p = np.clip(p, 1e-9, 1 - 1e-9)
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    ece = sum((idx == b).mean() * abs(p[idx == b].mean() - y[idx == b].mean()) for b in range(bins) if (idx == b).any())
    return {"brier": float(np.mean((p - y) ** 2)),
            "log_loss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
            "ece": float(ece), "mean_pd": float(p.mean())}


def run_with_labels(pd_: np.ndarray, y: np.ndarray, current_k: float, n_boot: int = 500, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    k_hat = fit_k(pd_, y)
    boots = []
    for _ in range(n_boot):
        i = rng.integers(0, len(y), len(y))
        boots.append(fit_k(pd_[i], y[i]))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    out = {"n": int(len(y)), "observed_default_rate": float(y.mean()), "k_mle": k_hat, "k_ci95": [float(lo), float(hi)],
           "current_k": current_k, "current_k_inside_ci": bool(lo <= current_k <= hi),
           "implied_target_rate": float(k_hat * UCI_BASE_RATE / (1 - UCI_BASE_RATE) /
                                        (1 + k_hat * UCI_BASE_RATE / (1 - UCI_BASE_RATE))),
           "metrics": {"k=1 (không điều chỉnh)": metrics(pd_, y),
                       f"k={current_k} (hiện hành)": metrics(shift(pd_, current_k), y),
                       f"k={k_hat:.3f} (MLE)": metrics(shift(pd_, k_hat), y)}}
    return out


def self_test() -> dict:
    """Kiểm tra công cụ: dùng PD UCI có sẵn của một mô hình thay thế, rồi mô phỏng danh mục đích có tỷ lệ vỡ nợ khác bằng
    cách lấy lại mẫu (dịch nhãn). Lý thuyết: k_MLE phải xấp xỉ k_prior_shift = odds(đích)/odds(UCI)."""
    import pandas as pd
    from sklearn.ensemble import HistGradientBoostingClassifier
    from src.config import CATEGORICAL_COLS
    from src.data.cleaning import clean_categorical_codes
    from src.data.load_data import load_raw_data
    from src.data.split import split_train_test
    from src.features.feature_engineering import add_derived_features
    from src.features.preprocessing import build_preprocessor, fit_transform_preprocessor

    df = clean_categorical_codes(load_raw_data())
    Xtr, Xte, ytr, yte = split_train_test(df, random_state=42)
    Xf, med = add_derived_features(Xtr)
    Xt = add_derived_features(Xte, med)
    Xt = Xt[0] if isinstance(Xt, tuple) else Xt
    cols = [c for c in Xf.columns if c not in CATEGORICAL_COLS]
    pre = build_preprocessor(cols)
    A, _ = fit_transform_preprocessor(pre, Xf)
    B = pre.transform(Xt)
    m = HistGradientBoostingClassifier(max_depth=4, learning_rate=0.08, max_iter=200, random_state=42)
    # hiệu chỉnh isotonic trên phần giữ lại của train để PD sát tần suất như model 1
    from sklearn.isotonic import IsotonicRegression
    n = len(A)
    cut = int(n * 0.75)
    m.fit(A.iloc[:cut], ytr.iloc[:cut])
    iso = IsotonicRegression(out_of_bounds="clip", y_min=1e-4, y_max=1 - 1e-4).fit(m.predict_proba(A.iloc[cut:])[:, 1], ytr.iloc[cut:])
    p = iso.predict(m.predict_proba(B)[:, 1])
    y = yte.to_numpy().astype(float)
    res = {"source": "tập kiểm tra UCI (6.000), mô hình thay thế HistGB + isotonic; chỉ để kiểm tra công cụ", "cases": []}
    rng = np.random.default_rng(1)
    for target in (0.22, 0.15, 0.108, 0.08, 0.04):
        pos, neg = np.where(y == 1)[0], np.where(y == 0)[0]
        # lấy mẫu lại để đạt tỷ lệ vỡ nợ đích (label shift: P(x|y) giữ nguyên)
        n_tot = 6000
        npos = int(round(n_tot * target))
        idx = np.concatenate([rng.choice(pos, npos, replace=True), rng.choice(neg, n_tot - npos, replace=True)])
        r = run_with_labels(p[idx], y[idx], current_k=0.425, n_boot=200)
        r["target_rate"] = target
        r["k_prior_shift_theory"] = k_from_target_rate(target)
        res["cases"].append(r)
        print(f"đích {target:.3f}: k_MLE={r['k_mle']:.3f} CI95=[{r['k_ci95'][0]:.3f}; {r['k_ci95'][1]:.3f}] "
              f"lý thuyết={r['k_prior_shift_theory']:.3f}  0,425 trong CI? {r['current_k_inside_ci']}", flush=True)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--target-rate", type=float)
    ap.add_argument("--current-k", type=float, default=0.425)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "outputs" / "pd_factor" / "result.json"))
    a = ap.parse_args()
    if a.target_rate:
        k = k_from_target_rate(a.target_rate)
        res = {"mode": "B_target_rate", "target_rate": a.target_rate, "k": k,
               "set_env": f"PD_ODDS_FACTOR={k:.4f}  (hoặc PD_TARGET_BASE_RATE={a.target_rate})"}
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return
    if a.self_test:
        res = {"mode": "self_test", **self_test()}
    elif a.csv:
        import pandas as pd
        d = pd.read_csv(a.csv)
        res = {"mode": "A_labels", **run_with_labels(d["pd"].to_numpy(float), d["y"].to_numpy(float), a.current_k)}
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        ap.error("cần --csv, --target-rate hoặc --self-test")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
