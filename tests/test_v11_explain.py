"""
Kiểm thử giải thích nâng cao (SHAP theo nhóm + đối chiếu dữ liệu + what-if).

Không cần xgboost/shap: hàm lõi là numpy/pandas thuần; phần điều phối (explain_service) được
kiểm bằng model thay thế (sklearn HistGradientBoosting) và SHAP giả — chỉ để kiểm ĐƯỜNG DẪN
dữ liệu và hình dạng kết quả, KHÔNG kiểm giá trị SHAP thật của XGBoost.
"""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.explainability.counterfactual import RAW_INPUTS, build_scenarios, run_counterfactual
from src.explainability.factor_analysis import (
    build_groups, feature_family, pd_percentile, percentile_of, summarize_shap,
)

ROOT = Path(__file__).resolve().parents[1]
REF_PATH = ROOT / "models" / "v4" / "explain_reference.json"
MANIFEST = json.loads((ROOT / "models" / "v4" / "manifest.json").read_text(encoding="utf-8"))
COLS = MANIFEST["feature_columns"]


@pytest.fixture(scope="module")
def ref():
    return json.loads(REF_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- nhóm yếu tố
def test_every_feature_has_a_family():
    groups = build_groups(COLS)
    covered = [m for g in groups for m in g["members"]]
    assert sorted(covered) == sorted(COLS)
    assert {g["id"] for g in groups} == {"limit", "delay", "balance", "utilization", "repayment"}


@pytest.mark.parametrize("name,family", [
    ("PAY_1", "delay"), ("num__MAX_DELAY", "delay"), ("UTIL_RATIO_3", "utilization"),
    ("PAY_RATIO_2", "repayment"), ("BILL_AMT4", "balance"), ("LIMIT_BAL", "limit"), ("SEX_2", "other"),
])
def test_feature_family(name, family):
    assert feature_family(name) == family


def test_group_sum_equals_member_sum_additivity():
    shap = {c: 0.01 * (i % 7 - 3) for i, c in enumerate(COLS)}
    groups, feats = summarize_shap(shap, build_groups(COLS))
    assert sum(g["shap_sum"] for g in groups) == pytest.approx(sum(shap.values()))
    assert len(feats) == len(COLS)
    assert abs(feats[0]["shap"]) >= abs(feats[-1]["shap"])  # đã sắp theo |SHAP|


def test_emphasis_increases_contrast():
    shap = {c: 0.0 for c in COLS}
    shap["PAY_1"], shap["PAY_2"], shap["DELAY_MONTHS"] = 0.6, 0.3, 0.3      # nhóm delay = 1.2
    shap["UTIL_RATIO_1"] = 0.2                                              # nhóm utilization = 0.2
    shap["BILL_AMT1"] = -0.1
    groups, _ = summarize_shap(shap, build_groups(COLS))
    top, second = groups[0], groups[1]
    assert top["id"] == "delay" and top["key"] and top["emphasis"] == pytest.approx(1.0)
    # tương phản: tỷ lệ emphasis nhỏ hơn tỷ lệ share (làm yếu tố nhỏ mờ đi so với yếu tố lớn)
    assert second["emphasis"] / top["emphasis"] < second["share"] / top["share"]
    assert top["direction"] == "up"


def test_percentile_and_relative_impact():
    grid = list(np.linspace(0, 100, 101))
    assert percentile_of(50, grid) == pytest.approx(50)
    assert percentile_of(-5, grid) == pytest.approx(0)
    assert pd_percentile(0.3, [0.1, 0.2, 0.3, 0.4]) == pytest.approx(75)
    shap = {"PAY_1": 0.6}
    _, feats = summarize_shap(shap, build_groups(["PAY_1"]), feature_values={"PAY_1": 2},
                              global_importance={"PAY_1": 0.3}, grids={"PAY_1": grid})
    assert feats[0]["relative_impact"] == pytest.approx(2.0)   # gấp 2 lần mức điển hình
    assert feats[0]["percentile"] is not None


# ---------------------------------------------------------------- dữ liệu tham chiếu
def test_reference_file_is_in_manifest_and_matches_sha():
    import hashlib
    digest = hashlib.sha256(REF_PATH.read_bytes()).hexdigest()
    assert MANIFEST["files"]["explain_reference.json"] == digest


def test_reference_content(ref):
    assert ref["raw_inputs"] == RAW_INPUTS
    assert len(ref["reference_rows"]) == 1000
    assert 0.15 < ref["default_rate"] < 0.30
    # dữ liệu cho thấy trễ 2 tháng nguy hiểm hơn nhiều so với đúng hạn
    rates = ref["pay_status_rates"]["PAY_1"]
    assert rates["2"]["rate"] > rates["0"]["rate"] + 0.3
    assert len(ref["feature_grids"]["PAY_1"]) == 101


# ---------------------------------------------------------------- what-if
BASE = {
    "LIMIT_BAL": 50000, "SEX": 2, "EDUCATION": 2, "MARRIAGE": 1, "AGE": 30,
    "PAY_1": 2, "PAY_2": 2, "PAY_3": 1, "PAY_4": 0, "PAY_5": 0, "PAY_6": 0,
    "BILL_AMT1": 48000, "BILL_AMT2": 47000, "BILL_AMT3": 45000, "BILL_AMT4": 40000, "BILL_AMT5": 38000, "BILL_AMT6": 30000,
    "PAY_AMT1": 0, "PAY_AMT2": 500, "PAY_AMT3": 800, "PAY_AMT4": 1000, "PAY_AMT5": 1000, "PAY_AMT6": 1000,
}


def _toy_pd(df):
    """PD giả đơn điệu: tăng theo mức trễ hạn và dư nợ, giảm theo số đã trả — chỉ để kiểm logic."""
    delay = df[[f"PAY_{i}" for i in range(1, 7)]].clip(lower=0).sum(axis=1)
    util = df["BILL_AMT1"] / df["LIMIT_BAL"].clip(lower=1)
    paid = df[[f"PAY_AMT{i}" for i in range(1, 4)]].sum(axis=1) / df["LIMIT_BAL"].clip(lower=1)
    z = -2.2 + 0.5 * delay + 0.8 * util - 3.0 * paid
    return 1 / (1 + np.exp(-z.to_numpy()))


def _risk(p):
    return {"level": 1 + int(p > 0.2) + int(p > 0.4) + int(p > 0.6), "label": "x"}


def test_scenarios_use_data_driven_targets(ref):
    sc = build_scenarios({k: BASE[k] for k in RAW_INPUTS}, ref)
    kinds = {s["kind"] for s in sc}
    assert {"set_pay_status", "pay_full", "clear_delays"} <= kinds
    # mức trạng thái mục tiêu phải là mức có tỷ lệ vỡ nợ thấp hơn trong dữ liệu
    for s in sc:
        if s["kind"] == "set_pay_status" and s["direction"] == "better":
            ch = s["changes"][0]
            rates = ref["pay_status_rates"][ch["feature"]]
            assert rates[str(int(ch["to"]))]["rate"] < rates[str(int(ch["from"]))]["rate"]


def test_counterfactual_ranks_by_effect_and_builds_path(ref):
    out = run_counterfactual(BASE, _toy_pd, _risk, ref)
    imp = out["improvements"]
    assert imp, "phải có ít nhất 1 cách giảm PD"
    deltas = [s["delta"] for s in imp]
    assert deltas == sorted(deltas)              # giảm nhiều nhất trước
    assert all(d < 0 for d in deltas)
    assert all(s["pd_after"] < out["pd_current"] for s in imp)
    assert out["path"] and out["path"][0]["cumulative_delta"] < 0
    cum = [p["cumulative_delta"] for p in out["path"]]
    assert cum == sorted(cum, reverse=True)      # tích luỹ ngày càng giảm
    assert all(s["delta"] > 0 for s in out["stresses"])


def test_counterfactual_without_reference_still_works():
    out = run_counterfactual(BASE, _toy_pd, _risk, None)
    assert out["pd_current"] > 0


def test_good_customer_has_fewer_levers(ref):
    good = dict(BASE, PAY_1=0, PAY_2=0, PAY_3=0, BILL_AMT1=1000, PAY_AMT1=1000)
    out_bad = run_counterfactual(BASE, _toy_pd, _risk, ref)
    out_good = run_counterfactual(good, _toy_pd, _risk, ref)
    assert out_good["pd_current"] < out_bad["pd_current"]
    assert len(out_good["improvements"]) <= len(out_bad["improvements"])

def _build_surrogate_test_data(n=2000):
    """Tạo dữ liệu tổng hợp có thể tái lập, không phụ thuộc dt.xlsx."""
    rng = np.random.default_rng(42)

    df = pd.DataFrame([BASE.copy() for _ in range(n)])

    df["LIMIT_BAL"] = rng.integers(10000, 500001, size=n)
    df["AGE"] = rng.integers(21, 70, size=n)
    df["SEX"] = rng.integers(1, 3, size=n)
    df["EDUCATION"] = rng.integers(1, 5, size=n)
    df["MARRIAGE"] = rng.integers(1, 4, size=n)

    risk = rng.integers(0, 4, size=n)

    for i in range(1, 7):
        df[f"PAY_{i}"] = np.clip(
            risk + rng.integers(-2, 2, size=n),
            -2,
            5,
        )

        df[f"BILL_AMT{i}"] = (
            df["LIMIT_BAL"]
            * rng.uniform(0.05, 1.0, size=n)
        ).astype(int)

        df[f"PAY_AMT{i}"] = (
            df[f"BILL_AMT{i}"]
            * rng.uniform(0.0, 0.5, size=n)
        ).astype(int)

    probabilities = _toy_pd(df)
    df["DEFAULT"] = (probabilities >= 0.5).astype(int)

    assert df["DEFAULT"].nunique() == 2

    return df
# ---------------------------------------------------------------- điều phối (model thay thế)
def test_build_explanation_with_surrogate(ref, monkeypatch):
    joblib = pytest.importorskip("joblib")
    import sys
    import types
    try:
        import shap  # noqa: F401
    except ImportError:  # máy kiểm thử không có shap: chèn module giả để import được shap_analysis
        monkeypatch.setitem(sys.modules, "shap", types.ModuleType("shap"))
    from sklearn.ensemble import HistGradientBoostingClassifier

    from backend.api.schemas.customer import CustomerInput
    from backend.services import explain_service as svc
    from backend.services.model_loader import registry
    from src.data.cleaning import clean_categorical_codes
    from src.features.feature_engineering import add_derived_features

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pre = joblib.load(ROOT / "models" / "v4" / "preprocessor.joblib")
        medians = joblib.load(ROOT / "models" / "v4" / "feature_medians.joblib")
        df = clean_categorical_codes(_build_surrogate_test_data()).reset_index(drop=True)
        y = df["DEFAULT"].astype(int)
        fe = add_derived_features(df.drop(columns=["DEFAULT"]), medians=medians)[COLS]
        names = pre.get_feature_names_out()
        X = pd.DataFrame(pre.transform(fe), columns=names)
        model = HistGradientBoostingClassifier(max_iter=60, random_state=0).fit(X, y)

    class IdentityCal:
        def predict(self, p):
            return np.asarray(p)

    registry.preprocessor, registry.feature_medians = pre, medians
    registry.prediction_models, registry.calibrator = model, IdentityCal()
    registry.feature_columns, registry.explain_reference = COLS, ref
    registry.v4_active, registry.loaded, registry._explain_cache = True, True, {}

    rng_mean = X.mean()

    def fake_shap(_model, row):  # SHAP giả theo occlusion vs trung bình — chỉ để kiểm hình dạng
        p0 = model.predict_proba(row)[:, 1][0]
        out = {}
        for c in row.columns:
            r2 = row.copy()
            r2[c] = rng_mean[c]
            out[c] = float(p0 - model.predict_proba(r2)[:, 1][0])
        return {"base_value": float(y.mean()), "shap_values": out}

    monkeypatch.setattr(svc, "explain_single_customer", fake_shap)
    # global importance giả (không cần thư viện shap): mỗi đặc trưng 0.05
    monkeypatch.setattr(svc, "_global_importance", lambda _ref: {_strip(n): 0.05 for n in names})

    customer = CustomerInput(**BASE)
    from backend.services.inference_service import _preprocess
    out = svc.build_explanation(customer, _preprocess(customer), model)
    assert out is not None
    for key in ("probability_default", "risk_level", "pd_percentile", "groups", "features", "what_if", "notes"):
        assert key in out and out[key] is not None
    assert 0 <= out["pd_percentile"] <= 100
    assert out["groups"][0]["key"] is True
    assert sum(g["share"] for g in out["groups"]) == pytest.approx(1.0)
    assert out["what_if"]["pd_current"] == pytest.approx(out["probability_default"], abs=1e-3)
    assert out["what_if"]["improvements"]


def _strip(n):
    import re
    return re.sub(r"^(num__|cat__)", "", n)
