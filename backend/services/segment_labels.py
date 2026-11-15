"""
Đặt tên phân khúc TỰ ĐỘNG từ hồ sơ thật của từng cụm (không bịa): so hạn mức, mức sử dụng tín dụng, số tháng trễ hạn
của cụm với trung bình toàn bộ rồi mô tả bằng lời; xếp hạng theo tỷ lệ vỡ nợ quan sát được.
Tên chỉ là mô tả dựa trên dữ liệu, người phụ trách nghiệp vụ nên xác nhận trước khi dùng chính thức.
"""
from __future__ import annotations


def _wmean(clusters, key):
    tot = sum(c["n"] for c in clusters)
    vals = [(c["n"], c["profile"].get(key)) for c in clusters if c["profile"].get(key) is not None]
    return sum(n * v for n, v in vals) / tot if vals and tot else None


def _level(v, mean, hi=1.25, lo=0.8):
    if v is None or not mean:
        return None
    return "cao" if v >= mean * hi else "thấp" if v <= mean * lo else "trung bình"


def label_clusters(clusters: list[dict]) -> dict[int, dict]:
    """clusters: danh sách {id, n, default_rate, profile{LIMIT_BAL, UTIL_RATIO_1, DELAY_MONTHS}} -> {id: {name, rank, description}}"""
    if not clusters:
        return {}
    ranked = sorted(clusters, key=lambda c: c["default_rate"])
    order = {c["id"]: i for i, c in enumerate(ranked)}   # 0 = vỡ nợ thấp nhất
    n = len(ranked)
    tiers = ["rủi ro thấp", "rủi ro trung bình", "rủi ro cao"] if n == 3 else \
            ["rủi ro thấp", "rủi ro thấp đến trung bình", "rủi ro trung bình", "rủi ro rất cao"] if n == 4 else \
            [f"nhóm {i + 1}/{n} (vỡ nợ tăng dần)" for i in range(n)]
    m_lim, m_utl = _wmean(clusters, "LIMIT_BAL"), _wmean(clusters, "UTIL_RATIO_1")
    m_del = _wmean(clusters, "DELAY_MONTHS")
    out = {}
    for c in clusters:
        p = c["profile"]
        lim, utl, dly = _level(p.get("LIMIT_BAL"), m_lim), _level(p.get("UTIL_RATIO_1"), m_utl), _level(p.get("DELAY_MONTHS"), m_del, 1.4, 0.6)
        parts = []
        if lim: parts.append(f"hạn mức {lim}")
        if utl: parts.append(f"mức sử dụng tín dụng {utl}")
        if dly: parts.append(f"trễ hạn {dly}")
        i = order[c["id"]]
        out[c["id"]] = {
            "name": f"Nhóm {tiers[i]}",
            "rank": i + 1,
            "description": ("; ".join(parts) or "chưa đủ dữ liệu mô tả") +
                           f" (vỡ nợ quan sát {c['default_rate'] * 100:.1f}%, {c['n']} hồ sơ)",
        }
    return out
