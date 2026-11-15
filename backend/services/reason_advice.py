"""Diễn giải SHAP thành lời khuyên dễ hiểu cho người dùng cuối (không lộ giá trị SHAP thô).

Mỗi yếu tố có: tên thân thiện, lời khuyên khi nó làm TĂNG rủi ro, và lời ghi nhận khi nó GIẢM rủi ro.
Các thuộc tính nhân khẩu (giới tính, học vấn, hôn nhân, tuổi) không đưa vào lời khuyên vì người dùng không thể
"khắc phục" và để tránh gợi ý mang tính phân biệt đối xử.
"""
import re

_SKIP = {"SEX", "EDUCATION", "MARRIAGE", "AGE"}

_STATIC = {
    "DELAY_MONTHS": ("Số tháng thanh toán trễ hạn",
                     "Trong 6 tháng gần nhất có nhiều tháng trả trễ. Hãy đặt nhắc lịch/tự động trích nợ để trả đủ tối thiểu trước ngày đến hạn; mỗi tháng đúng hạn sẽ kéo rủi ro xuống dần.",
                     "Hầu như bạn trả đúng hạn trong 6 tháng gần nhất."),
    "MAX_DELAY": ("Mức trễ hạn nặng nhất",
                  "Từng có tháng trễ hạn kéo dài. Ưu tiên tất toán khoản đang quá hạn trước, rồi giữ lịch trả đều để các tháng trễ cũ lùi xa dần.",
                  "Bạn chưa có tháng trễ hạn kéo dài."),
    "LIMIT_BAL": ("Hạn mức thẻ",
                  "Hạn mức hiện thấp so với nhu cầu chi tiêu nên dễ chạm trần. Giảm chi tiêu trên thẻ hoặc làm việc với ngân hàng để xem xét tăng hạn mức khi hồ sơ trả nợ tốt.",
                  "Hạn mức thẻ của bạn ở mức an toàn so với chi tiêu."),
    "AVG_UTIL_RATIO": ("Tỷ lệ dùng hạn mức trung bình",
                       "Bạn đang dùng quá nhiều hạn mức. Cố gắng giữ dư nợ dưới khoảng 30–50% hạn mức bằng cách trả bớt dư nợ hoặc chia nhỏ chi tiêu.",
                       "Bạn dùng hạn mức ở mức vừa phải."),
    "BILL_TREND": ("Xu hướng dư nợ sao kê",
                   "Dư nợ sao kê đang tăng dần qua các tháng. Hãy kiểm soát chi tiêu và trả nhiều hơn số mới phát sinh để dư nợ quay đầu giảm.",
                   "Dư nợ sao kê đang ổn định hoặc giảm."),
    "PAY_AMT_TREND": ("Xu hướng số tiền đã trả",
                      "Số tiền trả mỗi tháng đang giảm. Hãy duy trì hoặc tăng dần mức trả, tốt nhất cao hơn mức tối thiểu.",
                      "Số tiền trả của bạn ổn định hoặc tăng."),
}

_DYN = [
    (r"^PAY_(\d)$", lambda m: (
        "Tình trạng thanh toán gần nhất" if m == "1" else f"Tình trạng thanh toán tháng thứ {m} (tính ngược)",
        "Tháng này bị trả trễ hoặc chỉ trả tối thiểu/không trả. Hãy trả đủ và đúng hạn; nếu chưa đủ tiền, ít nhất trả đủ mức tối thiểu trước hạn.",
        "Tháng này bạn thanh toán đúng hạn.")),
    (r"^PAY_AMT(\d)$", lambda m: (
        f"Số tiền đã trả tháng thứ {m} (tính ngược)",
        "Số tiền trả tháng này thấp so với dư nợ. Trả nhiều hơn mức tối thiểu (lý tưởng là toàn bộ sao kê) để dư nợ không tích lũy.",
        "Số tiền trả tháng này tương xứng với dư nợ.")),
    (r"^BILL_AMT(\d)$", lambda m: (
        f"Dư nợ sao kê tháng thứ {m} (tính ngược)",
        "Dư nợ tháng này cao. Hạn chế chi tiêu không thiết yếu và trả bớt dư nợ trước kỳ sao kê.",
        "Dư nợ tháng này ở mức thấp.")),
    (r"^UTIL_RATIO_(\d)$", lambda m: (
        f"Tỷ lệ dùng hạn mức tháng thứ {m} (tính ngược)",
        "Tháng này bạn dùng gần hết hạn mức. Giữ dư nợ dưới 30–50% hạn mức.",
        "Tháng này bạn dùng hạn mức vừa phải.")),
    (r"^PAY_RATIO_(\d)$", lambda m: (
        f"Tỷ lệ trả so với dư nợ tháng thứ {m} (tính ngược)",
        "Bạn trả được rất ít so với dư nợ tháng đó. Tăng số tiền trả lên gần bằng dư nợ sao kê.",
        "Bạn trả được phần lớn dư nợ tháng đó.")),
]


def describe(raw_name: str):
    """Trả (label, advice_up, note_down) hoặc None nếu yếu tố không nên hiển thị."""
    key = raw_name.split("__")[-1]
    if key in _SKIP:
        return None
    if key in _STATIC:
        return _STATIC[key]
    for pat, fn in _DYN:
        m = re.match(pat, key)
        if m:
            return fn(m.group(1))
    return None


def build_reasons(shap_values: dict, n_up: int = 3, n_down: int = 2):
    """Trả (risk_up, risk_down): danh sách dict {factor, advice|note} đã sắp theo mức ảnh hưởng, gộp trùng tên."""
    ranked = sorted(shap_values.items(), key=lambda kv: abs(kv[1]), reverse=True)
    up, down, seen_up, seen_down = [], [], set(), set()
    for name, val in ranked:
        d = describe(name)
        if d is None or val == 0:
            continue
        label, advice, good = d
        if val > 0 and label not in seen_up and len(up) < n_up:
            seen_up.add(label); up.append({"factor": label, "direction": "tăng rủi ro", "advice": advice})
        elif val < 0 and label not in seen_down and len(down) < n_down:
            seen_down.add(label); down.append({"factor": label, "direction": "giảm rủi ro", "note": good})
    return up, down
