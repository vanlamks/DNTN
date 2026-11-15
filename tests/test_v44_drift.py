import numpy as np
import pandas as pd
from src.monitoring.drift import (build_reference, compute_drift, psi, level, synthetic_shift, PSI_WARN, PSI_ALERT)


def _df(n=5000, seed=0):
    r = np.random.default_rng(seed)
    return pd.DataFrame({"LIMIT_BAL": r.lognormal(11.5, 0.7, n).round(-3), "AGE": r.integers(21, 70, n),
                         "PAY_1": r.choice([-1, 0, 0, 0, 1, 2], n), "PAY_2": r.choice([-1, 0, 0, 1], n),
                         "PAY_3": r.choice([-1, 0, 0, 1], n), "BILL_AMT1": r.gamma(2, 30000, n),
                         "BILL_AMT2": r.gamma(2, 30000, n), "PAY_AMT1": r.gamma(1.5, 4000, n), "PAY_AMT2": r.gamma(1.5, 4000, n)})


def test_psi_zero_for_identical_and_symmetric_positive():
    p = [0.2, 0.3, 0.5]
    assert psi(p, p) == 0
    assert psi(p, [0.4, 0.3, 0.3]) > 0


def test_same_distribution_is_stable():
    ref = build_reference(_df(8000, 1))
    res = compute_drift(ref, _df(2000, 2).to_dict("records"))
    assert res["overall"] == "ok" and res["max_psi"] < PSI_WARN


def test_shifted_batch_is_flagged():
    base = _df(8000, 1)
    ref = build_reference(base)
    res = compute_drift(ref, synthetic_shift(base, n=500).to_dict("records"))
    assert res["overall"] == "alert" and res["max_psi"] > PSI_ALERT
    assert res["small_sample"] is False


def test_small_sample_and_empty():
    ref = build_reference(_df(3000, 1))
    assert compute_drift(ref, _df(30, 3).to_dict("records"))["small_sample"] is True
    e = compute_drift(ref, [])
    assert e["items"] == [] and e["overall"] == "ok"


def test_pay_0_alias_and_level():
    ref = build_reference(_df(3000, 1))
    rows = [{"PAY_0": 2}] * 150
    r = compute_drift(ref, rows)
    assert any(i["feature"] == "PAY_1" for i in r["items"])
    assert level(0.05) == "ok" and level(0.15) == "warn" and level(0.3) == "alert"
