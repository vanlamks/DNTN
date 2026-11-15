"""
Phân tích "NẾU ĐẦU VÀO KHÁC ĐI" (counterfactual / what-if) cho model v4.

Ý tưởng: giữ nguyên hồ sơ khách, đổi từng đòn bẩy (trạng thái trả nợ, số đã trả, dư nợ, hạn
mức...) sang giá trị lấy TỪ DỮ LIỆU (nhóm khách không vỡ nợ), tính lại PD đã hiệu chỉnh bằng
CHÍNH pipeline suy luận, rồi xếp theo mức giảm PD. Nhờ đó hai khách có cùng PD vẫn phân biệt
được "cái gì đang kéo rủi ro lên và đổi cái gì thì hạ được".

Đây là PHÂN TÍCH ĐỘ NHẠY của model đã huấn luyện, KHÔNG phải lời khuyên tín dụng hay quan hệ
nhân quả: lịch sử đã xảy ra không đổi được; kết quả chỉ cho biết model phản ứng thế nào.

Hàm thuần numpy/pandas; model được tiêm vào qua `predict_pd` nên kiểm thử không cần xgboost.
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

PAY_COLS = [f"PAY_{i}" for i in range(1, 7)]
BILL_COLS = [f"BILL_AMT{i}" for i in range(1, 7)]
PAYAMT_COLS = [f"PAY_AMT{i}" for i in range(1, 7)]
RAW_INPUTS = ["LIMIT_BAL"] + PAY_COLS + BILL_COLS + PAYAMT_COLS

MIN_STATUS_SUPPORT = 100   # một mức trạng thái PAY phải có >= 100 khách trong dữ liệu mới được dùng làm mục tiêu
MIN_RATE_GAP = 0.01        # chỉ gợi ý mức có tỷ lệ vỡ nợ thấp hơn ít nhất 1 điểm %
TOP_PERIODS = (1, 2, 3)    # chỉ thử các kỳ gần nhất cho đòn bẩy theo kỳ (kỳ xa ít ý nghĩa)


def _num(v) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    return f if np.isfinite(f) else 0.0


def _status_rates(reference: dict | None, col: str) -> dict[int, dict]:
    if not reference:
        return {}
    raw = (reference.get("pay_status_rates") or {}).get(col) or {}
    return {int(k): v for k, v in raw.items()}


def _better_statuses(reference, col, current) -> list[int]:
    """Các mức trạng thái có tỷ lệ vỡ nợ thấp hơn mức hiện tại (theo dữ liệu), tốt nhất trước."""
    rates = _status_rates(reference, col)
    if not rates:  # không có dữ liệu tham chiếu -> mặc định: bỏ trễ hạn
        return [0] if current > 0 else []
    cur_rate = rates.get(int(current), {}).get("rate")
    out = []
    for status, info in rates.items():
        if status == int(current) or info.get("n", 0) < MIN_STATUS_SUPPORT:
            continue
        if cur_rate is None or info["rate"] < cur_rate - MIN_RATE_GAP:
            # chỉ chấp nhận chuyển sang mức "ít trễ hơn" (không đề xuất tăng trễ hạn như một cải thiện)
            if status < int(current):
                out.append((info["rate"], status))
    return [s for _, s in sorted(out)[:1]]  # mức tốt nhất duy nhất, tránh nhiều kịch bản gần giống nhau


def _worse_status(reference, col, current) -> int | None:
    rates = _status_rates(reference, col)
    if not rates:
        return 2 if current < 2 else None
    cur_rate = rates.get(int(current), {}).get("rate", 0.0)
    cands = [(info["rate"], s) for s, info in rates.items()
             if s > int(current) and info.get("n", 0) >= MIN_STATUS_SUPPORT and info["rate"] > cur_rate + 0.05]
    return max(cands)[1] if cands else None


def _lowrisk(reference, col, q):
    if not reference:
        return None
    return ((reference.get("lowrisk") or {}).get(col) or {}).get(q)


def _scenario(kind, changes: dict, base: dict, period=None, direction="better", meta=None):
    real = {k: v for k, v in changes.items() if abs(_num(v) - _num(base.get(k))) > 1e-9}
    if not real:
        return None
    sid = f"{kind}:{period}" if period is not None else kind
    return {
        "id": sid, "kind": kind, "period": period, "direction": direction,
        "changes": [{"feature": k, "from": _num(base.get(k)), "to": _num(v)} for k, v in real.items()],
        "meta": meta or {},
    }


def build_scenarios(base: dict, reference: dict | None = None) -> list[dict]:
    """Sinh các kịch bản (đòn bẩy đơn + khối) từ hồ sơ gốc `base` và dữ liệu tham chiếu."""
    b = {k: base.get(k) for k in RAW_INPUTS}
    out: list[dict | None] = []

    # --- Trạng thái trả nợ: chuyển sang mức tốt hơn (theo tỷ lệ vỡ nợ thật trong dữ liệu)
    for i in TOP_PERIODS:
        col = f"PAY_{i}"
        for status in _better_statuses(reference, col, _num(b[col])):
            out.append(_scenario("set_pay_status", {col: status}, b, i))
    # --- Trả đủ dư nợ kỳ liền trước
    for i in TOP_PERIODS:
        opening = max(0.0, _num(b[f"BILL_AMT{i + 1}"]))
        if opening > _num(b[f"PAY_AMT{i}"]) + 1e-9:
            out.append(_scenario("pay_full", {f"PAY_AMT{i}": opening}, b, i))
    # --- Tăng số trả lên mức điển hình của khách không vỡ nợ
    for i in TOP_PERIODS:
        target = _lowrisk(reference, f"PAY_AMT{i}", "p50")
        if target is not None and _num(b[f"PAY_AMT{i}"]) < target:
            out.append(_scenario("raise_payment", {f"PAY_AMT{i}": target}, b, i))
    # --- Giảm dư nợ về mức điển hình của khách không vỡ nợ
    for i in TOP_PERIODS:
        target = _lowrisk(reference, f"BILL_AMT{i}", "p50")
        if target is not None and _num(b[f"BILL_AMT{i}"]) > target:
            out.append(_scenario("lower_balance", {f"BILL_AMT{i}": target}, b, i))
    # --- Hạn mức (phía tổ chức cho vay)
    target = _lowrisk(reference, "LIMIT_BAL", "p50")
    if target is not None and _num(b["LIMIT_BAL"]) < target:
        out.append(_scenario("raise_limit", {"LIMIT_BAL": target}, b))

    # --- Khối: hết trễ hạn ở mọi kỳ
    delayed = {c: _better_statuses(reference, c, _num(b[c]))[0] if _better_statuses(reference, c, _num(b[c])) else 0
               for c in PAY_COLS if _num(b[c]) > 0}
    if delayed:
        out.append(_scenario("clear_delays", delayed, b, meta={"periods": [int(c[-1]) for c in delayed]}))
    # --- Khối: trả đủ 3 kỳ gần nhất
    full = {f"PAY_AMT{i}": max(0.0, _num(b[f"BILL_AMT{i + 1}"])) for i in TOP_PERIODS}
    full = {k: v for k, v in full.items() if v > _num(b[k]) + 1e-9}
    if len(full) > 1:
        out.append(_scenario("pay_full_recent", full, b, meta={"periods": [int(k[-1]) for k in full]}))
    # --- Khối: hạ mức dùng hạn mức về mức điển hình của khách không vỡ nợ
    util = (reference or {}).get("lowrisk_avg_util_median")
    limit = _num(b["LIMIT_BAL"])
    if util is not None and limit > 0:
        cap = float(util) * limit
        lowered = {c: cap for c in BILL_COLS if _num(b[c]) > cap}
        if lowered:
            out.append(_scenario("lower_utilization", lowered, b, meta={"target_util": float(util)}))

    # --- Kịch bản XẤU đi (stress): cho biết yếu tố nào model nhạy nhất với việc xấu đi
    worse = _worse_status(reference, "PAY_1", _num(b["PAY_1"]))
    if worse is not None:
        out.append(_scenario("set_pay_status", {"PAY_1": worse}, b, 1, direction="worse"))
    if _num(b["PAY_AMT1"]) > 0:
        out.append(_scenario("stop_payment", {"PAY_AMT1": 0.0}, b, 1, direction="worse"))
    hi = ((reference or {}).get("overall") or {}).get("BILL_AMT1", {}).get("p90")
    if hi is not None and _num(b["BILL_AMT1"]) < hi:
        out.append(_scenario("raise_balance", {"BILL_AMT1": hi}, b, 1, direction="worse"))
    return [s for s in out if s]


def _apply(state: dict, scenario: dict) -> dict:
    new = dict(state)
    for ch in scenario["changes"]:
        new[ch["feature"]] = ch["to"]
    return new


def _rows(states: list[dict], template: dict) -> pd.DataFrame:
    rows = []
    for st in states:
        r = dict(template)
        r.update({k: st[k] for k in RAW_INPUTS})
        rows.append(r)
    return pd.DataFrame(rows)


def run_counterfactual(
    base: dict,
    predict_pd: Callable[[pd.DataFrame], np.ndarray],
    risk_fn: Callable[[float], dict],
    reference: dict | None = None,
    *,
    top_k: int = 6,
    stress_k: int = 3,
    max_steps: int = 3,
    min_effect: float = 0.002,
) -> dict:
    """
    predict_pd(df_raw) -> mảng PD đã hiệu chỉnh (đúng pipeline suy luận). `base` chứa 19 đầu vào
    gốc của model (các cột còn lại, nếu có, được giữ nguyên làm khuôn).
    """
    template = {k: v for k, v in base.items() if k not in RAW_INPUTS}
    state0 = {k: _num(base.get(k)) for k in RAW_INPUTS}
    scenarios = build_scenarios(state0, reference)

    frame = _rows([state0] + [_apply(state0, s) for s in scenarios], template)
    pds = np.asarray(predict_pd(frame), dtype=float)
    pd0 = float(pds[0])
    risk0 = risk_fn(pd0)
    for s, p in zip(scenarios, pds[1:]):
        s["pd_before"] = round(pd0, 4)
        s["pd_after"] = round(float(p), 4)
        s["delta"] = round(float(p) - pd0, 4)
        s["risk_before"] = risk0
        s["risk_after"] = risk_fn(float(p))

    better = sorted((s for s in scenarios if s["direction"] == "better" and s["delta"] <= -min_effect),
                    key=lambda s: s["delta"])
    worse = sorted((s for s in scenarios if s["direction"] == "worse" and s["delta"] >= min_effect),
                   key=lambda s: -s["delta"])

    # --- Lộ trình tham lam: mỗi bước chọn đòn bẩy giảm PD nhiều nhất trên trạng thái đã đổi
    path = []
    state, pd_now, used = dict(state0), pd0, set()
    pool = [s for s in scenarios if s["direction"] == "better"]
    for step in range(1, max_steps + 1):
        cands = [s for s in pool if s["id"] not in used and any(
            abs(_num(state[c["feature"]]) - c["to"]) > 1e-9 for c in s["changes"])]
        if not cands:
            break
        nxt = [_apply(state, s) for s in cands]
        p_after = np.asarray(predict_pd(_rows(nxt, template)), dtype=float)
        j = int(np.argmin(p_after))
        if float(p_after[j]) - pd_now > -min_effect:
            break
        chosen = cands[j]
        used.add(chosen["id"])
        state = nxt[j]
        path.append({
            "step": step, "id": chosen["id"], "kind": chosen["kind"], "period": chosen["period"],
            "changes": chosen["changes"],
            "pd_after": round(float(p_after[j]), 4), "delta": round(float(p_after[j]) - pd_now, 4),
            "cumulative_delta": round(float(p_after[j]) - pd0, 4),
            "risk_after": risk_fn(float(p_after[j])),
        })
        pd_now = float(p_after[j])
        if risk_fn(pd_now)["level"] < risk0["level"]:
            break  # đã hạ được ít nhất 1 mức rủi ro

    return {
        "pd_current": round(pd0, 4), "risk_current": risk0,
        "improvements": better[:top_k], "stresses": worse[:stress_k], "path": path,
    }
