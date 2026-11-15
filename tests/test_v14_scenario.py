"""Kịch bản dự báo: hàm thuần, dùng hàm dự báo giả để kiểm logic đổi đầu vào, không cần model."""
import pytest

from src.scenario.scenarios import apply_changes, run_scenarios, MAX_SCENARIOS

BASE = {"LIMIT_BAL": 120000, "SEX": 2, "EDUCATION": 2, "MARRIAGE": 2, "AGE": 30,
        **{f"PAY_{i}": 0 for i in range(1, 7)},
        **{f"BILL_AMT{i}": 50000 for i in range(1, 7)},
        **{f"PAY_AMT{i}": 5000 for i in range(1, 7)}}
BASE["PAY_6"] = -2
BASE["BILL_AMT6"] = 0


def fake_predict(d):
    pdv = min(0.99, 0.05 + 0.08 * sum(max(0, d[f"PAY_{i}"]) for i in range(1, 7)) / 6
              + 0.2 * (1 - sum(d[f"PAY_AMT{i}"] for i in range(1, 7)) / 60000 > 0) * 0.5)
    return {"pd": round(pdv, 4), "score": round(850 - 500 * pdv, 1), "level": 1 + int(pdv * 5), "label": "x"}


def test_base_not_mutated_and_factor_applied():
    new = apply_changes(BASE, adjust={"pay_amt_factor": 0.5})
    assert BASE["PAY_AMT1"] == 5000 and new["PAY_AMT1"] == 2500.0


def test_delay_shift_skips_no_transaction_months():
    new = apply_changes(BASE, adjust={"delay_shift": 2})
    assert new["PAY_1"] == 2 and new["PAY_6"] == -2


def test_overrides_applied_after_adjust():
    new = apply_changes(BASE, overrides={"PAY_1": 3}, adjust={"delay_shift": 1})
    assert new["PAY_1"] == 3


@pytest.mark.parametrize("ov", [{"AGE": 17}, {"PAY_1": 10}, {"LIMIT_BAL": 5_000_000}, {"HACK": 1}])
def test_out_of_range_override_rejected(ov):
    with pytest.raises(ValueError):
        apply_changes(BASE, overrides=ov)


def test_adjust_result_out_of_range_rejected():
    with pytest.raises(ValueError):
        apply_changes({**BASE, "LIMIT_BAL": 300000}, adjust={"limit_factor": 5.0})   # 1,5 triệu > 1 triệu
    with pytest.raises(ValueError):
        apply_changes(BASE, adjust={"unknown": 1})


def test_run_scenarios_deltas_and_changes():
    out = run_scenarios(BASE, [{"name": "Trễ hạn", "adjust": {"delay_shift": 3}},
                               {"name": "Không đổi", "overrides": {}}], fake_predict)
    a, b = out["scenarios"]
    assert a["delta_pd"] > 0 and a["changes"] and a["result"]["pd"] == pytest.approx(out["base"]["pd"] + a["delta_pd"], abs=1e-4)
    assert b["delta_pd"] == 0 and b["changes"] == [] and not b["level_changed"]


def test_sweep_points_and_limits():
    out = run_scenarios(BASE, [], fake_predict, {"variable": "PAY_1", "values": [-1, 0, 1, 2, 3]})
    assert [p["value"] for p in out["sweep"]["points"]] == [-1, 0, 1, 2, 3]
    pds = [p["pd"] for p in out["sweep"]["points"]]
    assert pds == sorted(pds)
    out2 = run_scenarios(BASE, [], fake_predict, {"variable": "pay_amt_factor", "values": [0.5, 1.0, 1.5]})
    assert len(out2["sweep"]["points"]) == 3
    with pytest.raises(ValueError):
        run_scenarios(BASE, [], fake_predict, {"variable": "PAY_1", "values": [1]})
    with pytest.raises(ValueError):
        run_scenarios(BASE, [], fake_predict, {"variable": "SEX", "values": [1, 2]})
    with pytest.raises(ValueError):
        run_scenarios(BASE, [{}] * (MAX_SCENARIOS + 1), fake_predict)


def test_identity_when_factors_are_one():
    new = apply_changes(BASE, adjust={"pay_amt_factor": 1.0, "bill_factor": 1.0})
    assert all(new[k] == BASE[k] for k in BASE)


def test_paying_less_raises_following_balances():
    new = apply_changes(BASE, adjust={"pay_amt_factor": 0.0})
    assert new["PAY_AMT1"] == 0
    assert new["BILL_AMT1"] > BASE["BILL_AMT1"]           # trả ít hơn -> dư nợ cuối cao hơn
    assert new["BILL_AMT1"] - BASE["BILL_AMT1"] >= new["BILL_AMT2"] - BASE["BILL_AMT2"]   # lệch tích luỹ về kỳ gần nhất


def test_more_spending_raises_balance_and_payment_never_exceeds_owed():
    new = apply_changes(BASE, adjust={"bill_factor": 2.0, "pay_amt_factor": 5.0})
    for i in range(1, 7):
        nxt = new[f"BILL_AMT{i + 1}"] if i < 6 else 0
        spend_new = max(0, new[f"BILL_AMT{i}"] - nxt + new[f"PAY_AMT{i}"])
        assert new[f"PAY_AMT{i}"] <= nxt + spend_new + 1e-6
        assert new[f"BILL_AMT{i}"] >= -1e-6
