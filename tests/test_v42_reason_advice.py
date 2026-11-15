from backend.services.reason_advice import build_reasons


def test_reasons_split_up_down_with_advice_and_skip_demographics():
    up, down = build_reasons({"num__PAY_1": 0.9, "AGE": 0.8, "LIMIT_BAL": 0.3, "PAY_AMT4": -0.5, "SEX": -0.4})
    assert [r["factor"] for r in up] == ["Tình trạng thanh toán gần nhất", "Hạn mức thẻ"]
    assert all(r["advice"] for r in up)
    assert [r["factor"] for r in down] == ["Số tiền đã trả tháng thứ 4 (tính ngược)"]
    assert not any("tuổi" in r["factor"].lower() for r in up + down)
