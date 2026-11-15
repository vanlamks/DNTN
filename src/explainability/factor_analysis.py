"""
Phân tích SHAP theo NHÓM YẾU TỐ + đối chiếu với dữ liệu tham chiếu.

Vì sao cần: model v4 có 35 đặc trưng, trong đó nhiều đặc trưng gần như là cùng một tín
hiệu (PAY_1..PAY_6, DELAY_MONTHS, MAX_DELAY đều nói về "trễ hạn"; UTIL_RATIO_1..6 đều
nói về "mức dùng hạn mức"). SHAP chia đóng góp cho từng cột nên tín hiệu quan trọng bị
chẻ nhỏ, nhìn như 10 yếu tố ngang nhau. Gộp theo nhóm (cộng SHAP — vẫn đúng tính cộng
tính của SHAP) làm yếu tố chủ chốt nổi bật rõ hơn, và đối chiếu với dữ liệu để biết
giá trị của khách nằm ở đâu so với quần thể (phân vị) và ảnh hưởng này mạnh gấp mấy lần
mức điển hình.

Mọi hàm ở đây là numpy/pandas thuần — không cần model hay shap để kiểm thử.
LƯU Ý: SHAP ở đơn vị log-odds của XGBoost, KHÔNG phải điểm phần trăm xác suất; và đây là
mô tả mối liên hệ của model, không phải quan hệ nhân quả.
"""
from __future__ import annotations

import re

import numpy as np

# Họ đặc trưng — quy tắc ngữ nghĩa cố định, được KIỂM CHỨNG bằng tương quan trong dữ liệu
# (scripts/build_explain_reference.py ghi độ gắn kết `cohesion` của từng nhóm).
_FAMILY_RULES: list[tuple[str, re.Pattern]] = [
    ("limit", re.compile(r"^LIMIT_BAL$")),
    ("delay", re.compile(r"^(PAY_[1-6]|DELAY_MONTHS|MAX_DELAY)$")),
    ("balance", re.compile(r"^(BILL_AMT[1-6]|BILL_TREND)$")),
    ("utilization", re.compile(r"^(UTIL_RATIO_[1-6]|AVG_UTIL_RATIO)$")),
    ("repayment", re.compile(r"^(PAY_AMT[1-6]|PAY_RATIO_[1-5]|PAY_AMT_TREND)$")),
]
FAMILY_ORDER = ["delay", "utilization", "repayment", "balance", "limit", "other"]


def _strip(name: str) -> str:
    return re.sub(r"^(num__|cat__)", "", name)


def feature_family(name: str) -> str:
    n = _strip(name)
    for family, pattern in _FAMILY_RULES:
        if pattern.match(n):
            return family
    return "other"


def build_groups(feature_names, corr=None) -> list[dict]:
    """
    Nhóm đặc trưng theo họ. `corr` (DataFrame |tương quan| giữa các đặc trưng, tuỳ chọn) chỉ
    dùng để tính `cohesion` = tương quan tuyệt đối trung bình giữa các thành viên trong nhóm.
    """
    by_family: dict[str, list[str]] = {}
    for name in feature_names:
        by_family.setdefault(feature_family(name), []).append(name)
    groups = []
    for family in FAMILY_ORDER:
        members = by_family.get(family)
        if not members:
            continue
        cohesion = None
        if corr is not None and len(members) > 1:
            sub = corr.loc[[_strip(m) for m in members], [_strip(m) for m in members]].abs().values
            n = len(members)
            cohesion = float((sub.sum() - n) / (n * (n - 1)))
        groups.append({"id": family, "members": list(members), "cohesion": cohesion})
    return groups


def percentile_of(value, grid) -> float | None:
    """Phân vị (0..100) của `value` trong lưới 101 giá trị (p0..p100) của dữ liệu tham chiếu."""
    if value is None or grid is None or len(grid) < 2:
        return None
    g = np.asarray(grid, dtype=float)
    if not np.isfinite(value) or not np.all(np.isfinite(g)):
        return None
    # lưới có thể có nhiều giá trị trùng nhau (vd. 60% khách có PAY_1 = 0): lấy khoảng giữa
    lo = np.searchsorted(g, value, side="left")
    hi = np.searchsorted(g, value, side="right")
    if hi == lo:  # nằm giữa hai điểm lưới -> nội suy
        return float(np.interp(value, g, np.linspace(0, 100, len(g))))
    return float((lo + hi - 1) / 2 * 100 / (len(g) - 1))


def pd_percentile(pd_value: float, reference_pds) -> float | None:
    """Tỷ lệ % khách trong dữ liệu tham chiếu có PD thấp hơn hoặc bằng PD này."""
    if reference_pds is None or len(reference_pds) == 0:
        return None
    arr = np.asarray(reference_pds, dtype=float)
    return float(np.mean(arr <= pd_value) * 100)


def summarize_shap(
    shap_values: dict[str, float],
    groups: list[dict],
    feature_values: dict[str, float] | None = None,
    global_importance: dict[str, float] | None = None,
    grids: dict[str, list[float]] | None = None,
    key_coverage: float = 0.70,
    max_key_groups: int = 3,
    contrast_power: float = 1.5,
) -> tuple[list[dict], list[dict]]:
    """
    Trả về (groups_out, features_out).

    groups_out[i]: id, shap_sum (cộng thuần — giữ tính cộng tính SHAP), up/down (tổng phần
    tăng/giảm rủi ro trong nhóm), share (|shap_sum| / Σ|shap_sum| các nhóm), global_share
    (tỷ trọng quan trọng toàn cục của nhóm trong dữ liệu), key (nhóm chủ chốt), emphasis
    (0..1, độ tương phản = share^contrast_power chuẩn hoá — làm yếu tố lớn nổi hơn yếu tố nhỏ).

    features_out[i]: feature, group, shap, value (giá trị thật của khách), percentile (phân vị
    trong dữ liệu), global_share (tỷ trọng quan trọng toàn cục), relative_impact (|SHAP| gấp
    mấy lần mức |SHAP| trung bình của đặc trưng đó trong dữ liệu — mang dấu của SHAP).
    """
    name_to_group = {m: g["id"] for g in groups for m in g["members"]}
    g_total = sum(global_importance.values()) if global_importance else 0.0

    features_out = []
    for name, phi in shap_values.items():
        key = _strip(name)
        gi = global_importance.get(name, global_importance.get(key)) if global_importance else None
        value = None if feature_values is None else feature_values.get(name, feature_values.get(key))
        grid = None if grids is None else grids.get(name, grids.get(key))
        features_out.append({
            "feature": name,
            "group": name_to_group.get(name, feature_family(name)),
            "shap": float(phi),
            "value": None if value is None else float(value),
            "percentile": percentile_of(value, grid) if value is not None else None,
            "global_share": (gi / g_total) if (gi is not None and g_total > 0) else None,
            "relative_impact": (float(phi) / gi) if (gi is not None and gi > 1e-12) else None,
        })
    features_out.sort(key=lambda f: -abs(f["shap"]))

    groups_out = []
    for g in groups:
        vals = [float(shap_values[m]) for m in g["members"] if m in shap_values]
        if not vals:
            continue
        gs = None
        if global_importance and g_total > 0:
            gs = sum(global_importance.get(m, 0.0) for m in g["members"]) / g_total
        groups_out.append({
            "id": g["id"],
            "shap_sum": float(sum(vals)),
            "up": float(sum(v for v in vals if v > 0)),
            "down": float(sum(v for v in vals if v < 0)),
            "global_share": gs,
            "cohesion": g.get("cohesion"),
            "members": [m for m in g["members"] if m in shap_values],
        })
    total = sum(abs(g["shap_sum"]) for g in groups_out) or 1.0
    for g in groups_out:
        g["share"] = abs(g["shap_sum"]) / total
        g["direction"] = "up" if g["shap_sum"] > 1e-9 else "down" if g["shap_sum"] < -1e-9 else "neutral"
    groups_out.sort(key=lambda g: -abs(g["shap_sum"]))

    # Nhóm chủ chốt: những nhóm đầu tiên cho đến khi phủ >= key_coverage tổng ảnh hưởng ròng
    cumulative = 0.0
    for i, g in enumerate(groups_out):
        g["key"] = bool(i < max_key_groups and (cumulative < key_coverage or i == 0))
        cumulative += g["share"]
    top_contrast = (max(g["share"] for g in groups_out) ** contrast_power) if groups_out else 1.0
    for g in groups_out:
        g["emphasis"] = (g["share"] ** contrast_power / top_contrast) if top_contrast > 0 else 0.0
    return groups_out, features_out
