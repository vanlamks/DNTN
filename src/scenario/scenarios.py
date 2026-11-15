"""Kịch bản dự báo (what-if tự do): người dùng đổi đầu vào, hệ thống chạy lại CHÍNH pipeline dự báo.

Hàm thuần, không phụ thuộc FastAPI/DB: nhận hàm `predict_fn(dict) -> dict{pd, score, level, label}`
để dễ kiểm thử. Hai cách đổi đầu vào:
  - overrides: gán thẳng giá trị cho từng trường (vd. PAY_1 = 0, AGE = 40);
  - adjust: cú sốc theo nhóm, áp lên cả 6 tháng (vd. khả năng trả giảm 30%, trễ hạn thêm 1 kỳ).
Mọi giá trị sau khi đổi đều bị KIỂM khoảng hợp lệ (cùng khoảng với CustomerInput); vượt thì báo lỗi,
không âm thầm cắt. Đây là độ nhạy của mô hình, không phải lời khuyên tín dụng.
"""
from __future__ import annotations

MONTHS = range(1, 7)
FIELD_BOUNDS: dict[str, tuple[float, float]] = {"LIMIT_BAL": (1000, 1_000_000), "AGE": (18, 75)}
for _i in MONTHS:
    FIELD_BOUNDS[f"PAY_{_i}"] = (-2, 9)
    FIELD_BOUNDS[f"BILL_AMT{_i}"] = (-1_000_000, 2_000_000)
    FIELD_BOUNDS[f"PAY_AMT{_i}"] = (0, 2_000_000)
INT_FIELDS = {"AGE"} | {f"PAY_{i}" for i in MONTHS}

# Cú sốc theo nhóm: tên -> (mô tả, giới hạn giá trị)
ADJUST_BOUNDS: dict[str, tuple[float, float]] = {
    "limit_factor": (0.1, 5.0),      # nhân hạn mức tín dụng
    "bill_factor": (0.0, 5.0),       # nhân CHI TIÊU mới 6 tháng (dư nợ tự đổi theo)
    "pay_amt_factor": (0.0, 5.0),    # nhân số tiền trả 6 tháng
    "delay_shift": (-9, 9),          # cộng thêm số kỳ trễ cho các tháng đang ở trạng thái >= -1
}
MAX_SCENARIOS = 6
MAX_SWEEP_POINTS = 25


def _check_bounds(field: str, value: float) -> float:
    lo, hi = FIELD_BOUNDS[field]
    if not (lo <= value <= hi):
        raise ValueError(f"{field}={value} nằm ngoài khoảng cho phép [{lo}, {hi}]")
    return int(round(value)) if field in INT_FIELDS else float(value)


def _couple_repayment(out: dict, spend_factor: float, pay_factor: float) -> None:
    """Đổi chi tiêu / số tiền trả MÀ GIỮ ĐÚNG quan hệ sao kê (như biểu mẫu nhập theo tháng).

    Với kỳ i (1 = gần nhất, 6 = xa nhất): dư nợ cuối_i = dư nợ cuối_{i+1} + chi tiêu_i − đã trả_i.
    Chi tiêu_i suy ra từ dữ liệu gốc = BILL_i − BILL_{i+1} + PAY_AMT_i (không âm). Khi đổi, ta tính độ lệch
    dần từ kỳ xa nhất về kỳ gần nhất để dư nợ các kỳ sau đổi theo: trả ít hơn thì dư nợ cao hơn, chi tiêu
    nhiều hơn thì dư nợ cao hơn. Số đã trả mới không vượt số đang nợ (dư nợ kỳ trước + chi tiêu mới).
    Khi cả hai hệ số bằng 1 thì kết quả đúng bằng dữ liệu gốc (không làm lệch giá trị ban đầu).
    """
    d_next = 0.0     # độ lệch dư nợ cuối của kỳ i+1 (kỳ 7 = 0: không có nợ đầu kỳ thay đổi)
    for i in range(6, 0, -1):
        bill, pay = float(out[f"BILL_AMT{i}"]), float(out[f"PAY_AMT{i}"])
        nxt = float(out[f"BILL_AMT{i + 1}"]) if i < 6 else 0.0
        spend = max(0.0, bill - nxt + pay)
        d_spend = spend * (spend_factor - 1.0)
        owed = max(0.0, bill + pay + d_next + d_spend)          # đang nợ kỳ i sau thay đổi
        new_pay = min(pay * pay_factor, owed)
        d_cur = d_next + d_spend - (new_pay - pay)
        out[f"PAY_AMT{i}"] = new_pay
        out[f"BILL_AMT{i}"] = bill + d_cur
        d_next = d_cur


def apply_changes(base: dict, overrides: dict | None = None, adjust: dict | None = None) -> dict:
    """Trả bản sao của `base` sau khi áp adjust (nhóm) rồi overrides (từng trường). Ném ValueError nếu sai."""
    out = dict(base)
    for key in (adjust or {}):
        if key not in ADJUST_BOUNDS:
            raise ValueError(f"Cú sốc không hợp lệ: {key}")
        lo, hi = ADJUST_BOUNDS[key]
        if not (lo <= adjust[key] <= hi):
            raise ValueError(f"{key}={adjust[key]} nằm ngoài khoảng [{lo}, {hi}]")
    adj = adjust or {}
    if "limit_factor" in adj:
        out["LIMIT_BAL"] = out["LIMIT_BAL"] * adj["limit_factor"]
    if adj.get("bill_factor", 1) != 1 or adj.get("pay_amt_factor", 1) != 1:
        _couple_repayment(out, adj.get("bill_factor", 1.0), adj.get("pay_amt_factor", 1.0))
    if adj.get("delay_shift"):
        shift = int(round(adj["delay_shift"]))
        for i in MONTHS:
            if out[f"PAY_{i}"] >= -1:   # tháng "không phát sinh" (-2) giữ nguyên
                out[f"PAY_{i}"] = max(-1, min(9, out[f"PAY_{i}"] + shift))
    for key, val in (overrides or {}).items():
        if key not in FIELD_BOUNDS:
            raise ValueError(f"Trường không được phép thay đổi: {key}")
        out[key] = val
    for key in FIELD_BOUNDS:      # kiểm lại toàn bộ sau khi đổi (kể cả kết quả của phép nhân)
        out[key] = _check_bounds(key, float(out[key]))
    return out


def changed_fields(before: dict, after: dict) -> list[dict]:
    return [{"field": k, "from": before[k], "to": after[k]} for k in FIELD_BOUNDS if before[k] != after[k]]


def run_scenarios(base: dict, scenarios: list[dict], predict_fn, sweep: dict | None = None) -> dict:
    """scenarios: [{name, overrides, adjust}]; sweep: {variable, values: [...]} (variable là trường hoặc tên cú sốc)."""
    if len(scenarios) > MAX_SCENARIOS:
        raise ValueError(f"Tối đa {MAX_SCENARIOS} kịch bản mỗi lần")
    base_res = predict_fn(base)
    out_sc = []
    for sc in scenarios:
        new = apply_changes(base, sc.get("overrides"), sc.get("adjust"))
        res = predict_fn(new)
        out_sc.append({
            "name": sc.get("name") or "Kịch bản",
            "overrides": sc.get("overrides") or {}, "adjust": sc.get("adjust") or {},
            "changes": changed_fields(base, new),
            "result": res,
            "delta_pd": round(res["pd"] - base_res["pd"], 4),
            "delta_score": round(res["score"] - base_res["score"], 1),
            "level_changed": res["level"] != base_res["level"],
        })
    out_sweep = None
    if sweep:
        values = list(sweep.get("values") or [])
        if not (2 <= len(values) <= MAX_SWEEP_POINTS):
            raise ValueError(f"Quét cần từ 2 đến {MAX_SWEEP_POINTS} điểm")
        var = sweep["variable"]
        points = []
        for v in values:
            if var in ADJUST_BOUNDS:
                new = apply_changes(base, adjust={var: v})
            elif var in FIELD_BOUNDS:
                new = apply_changes(base, overrides={var: v})
            else:
                raise ValueError(f"Biến quét không hợp lệ: {var}")
            r = predict_fn(new)
            points.append({"value": v, "pd": r["pd"], "score": r["score"], "level": r["level"]})
        out_sweep = {"variable": var, "points": points}
    return {"base": base_res, "scenarios": out_sc, "sweep": out_sweep}
