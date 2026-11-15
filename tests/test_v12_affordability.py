"""Kiểm thử chỉ số khả năng chi trả (hàm thuần) và đặc trưng chuẩn bị huấn luyện."""
import math

import pytest
from pydantic import ValidationError

from backend.api.schemas.customer import ApplicantContext
from backend.services.affordability import assess_affordability, from_ntd
from backend.services.external_debt_summary import to_ntd
from src.features.applicant_features import APPLICANT_FEATURE_COLUMNS, applicant_feature_row, is_complete


def ctx(**kw):
    kw.setdefault("income_currency", "VND")
    return ApplicantContext(**kw)


# ------------------------------------------------------------------ schema
def test_rent_only_for_rent():
    with pytest.raises(ValidationError):
        ctx(housing_status="OWNED", monthly_rent=5_000_000)
    ctx(housing_status="RENT", monthly_rent=5_000_000)  # hợp lệ


def test_mortgage_only_for_mortgage():
    with pytest.raises(ValidationError):
        ctx(housing_status="RENT", monthly_mortgage_payment=1)


def test_household_consistency():
    with pytest.raises(ValidationError):
        ctx(household_size=3, num_dependents=3)           # phụ thuộc phải < quy mô hộ (đã gồm bản thân)
    # V29: chưa kết hôn vẫn có thể nuôi người phụ thuộc (cha mẹ, con) nên không còn ép household_size = 1
    assert ctx(has_family=False, household_size=4, num_dependents=2).household_size == 4
    with pytest.raises(ValidationError):
        ctx(housing_status="BIEN_HOA")                      # giá trị không hợp lệ
    with pytest.raises(ValidationError):
        ctx(monthly_rent=-1)


# ------------------------------------------------------------------ chỉ số
def test_renter_single_ratios_are_plain_division():
    a = assess_affordability(ctx(monthly_income=20_000_000, housing_status="RENT", monthly_rent=6_000_000,
                                 monthly_debt_payment=2_000_000))
    assert a["income_basis"] == "CÁ_NHÂN"
    assert a["ratios"]["housing"] == pytest.approx(0.30)
    assert a["ratios"]["dti"] == pytest.approx(0.10)
    assert a["ratios"]["obligations"] == pytest.approx(0.40)
    assert a["residual_income"] == pytest.approx(12_000_000, rel=1e-6)   # trả về đúng đồng tiền khai (VND)
    assert a["checks"]["housing_ratio"] == "HIGH"                         # 30% > 20%
    assert a["status"] == "HIGH"
    assert a["affects_model_pd"] is False


def test_owner_has_zero_housing_cost():
    a = assess_affordability(ctx(monthly_income=10_000_000, housing_status="OWNED", monthly_debt_payment=0))
    assert a["housing_cost"] == 0 and a["status"] == "LOW"


def test_family_uses_household_income_and_per_member():
    a = assess_affordability(ctx(monthly_income=15_000_000, has_family=True, household_size=4, num_dependents=2,
                                 household_income_monthly=40_000_000, housing_status="RENT",
                                 monthly_rent=8_000_000, monthly_debt_payment=4_000_000))
    assert a["income_basis"] == "HỘ_GIA_ĐÌNH"
    assert a["ratios"]["housing"] == pytest.approx(0.20)
    assert a["ratios"]["dti"] == pytest.approx(0.10)
    assert a["residual_per_member"] == pytest.approx((40 - 8 - 4) / 4 * 1e6, rel=1e-6)
    assert a["ratios"]["dependency"] == pytest.approx(0.5)
    assert a["status"] == "LOW"


def test_spouse_income_adds_when_no_household_total():
    a = assess_affordability(ctx(monthly_income=10_000_000, spouse_income_monthly=8_000_000, has_family=True,
                                 housing_status="OWNED", monthly_debt_payment=1_000_000))
    assert a["household_income"] == pytest.approx(18_000_000, rel=1e-6)
    assert a["household_income_source"] == "CÁ_NHÂN_CỘNG_VỢ_CHỒNG"


def test_household_lower_than_personal_warns():
    a = assess_affordability(ctx(monthly_income=20_000_000, household_income_monthly=10_000_000, has_family=True))
    assert any("thấp hơn thu nhập cá nhân" in w for w in a["warnings"])


def test_negative_residual_is_high_even_if_ratios_borderline():
    a = assess_affordability(ctx(monthly_income=10_000_000, housing_status="RENT", monthly_rent=8_000_000,
                                 monthly_debt_payment=4_000_000))
    assert a["residual_income"] < 0 and a["status"] == "HIGH"


def test_insufficient_data_and_missing_list():
    a = assess_affordability(ctx(employment_status="Lương cố định"))
    assert a["status"] == "INSUFFICIENT_DATA"
    assert "thu nhập cá nhân mỗi tháng" in a["missing"]
    assert "tình trạng nhà ở" in a["missing"]


def test_revenue_is_not_treated_as_income():
    a = assess_affordability(ctx(monthly_revenue=100_000_000, housing_status="OWNED", monthly_debt_payment=0))
    assert a["status"] == "INSUFFICIENT_DATA"
    assert any("doanh thu" in w.lower() for w in a["warnings"])


def test_income_history_volatility():
    a = assess_affordability(ctx(income_history_6m=[20e6, 5e6, 20e6, 5e6, 20e6, 5e6], housing_status="OWNED",
                                 monthly_debt_payment=1_000_000))
    assert a["ratios"]["income_cv"] == pytest.approx(0.6, abs=1e-6)
    assert a["checks"]["income_volatility"] == "HIGH" and a["status"] == "HIGH"
    assert a["income_months_used"] == 6


def test_currency_roundtrip_and_ratio_independent_of_currency():
    vnd = assess_affordability(ctx(monthly_income=20_000_000, housing_status="RENT", monthly_rent=5_000_000,
                                   monthly_debt_payment=1_000_000))
    ntd_amt = lambda v: round(to_ntd(v, "VND"), 6)  # noqa: E731
    twd = assess_affordability(ctx(income_currency="NTD", monthly_income=ntd_amt(20_000_000), housing_status="RENT",
                                   monthly_rent=ntd_amt(5_000_000), monthly_debt_payment=ntd_amt(1_000_000)))
    assert twd["ratios"]["obligations"] == pytest.approx(vnd["ratios"]["obligations"], rel=1e-6)
    assert from_ntd(to_ntd(123456.0, "USD"), "USD") == pytest.approx(123456.0)


def test_external_loans_added_with_incomplete_warning():
    a = assess_affordability(ctx(monthly_income=20_000_000, housing_status="OWNED", external_loans=[
        {"lender_type": "BANK", "currency": "VND", "outstanding_principal": 10_000_000, "monthly_payment": 2_000_000},
        {"lender_type": "OTHER_LENDER", "currency": "VND", "outstanding_principal": 1_000_000},
    ]))
    assert a["ratios"]["dti"] == pytest.approx(0.10)
    assert any("chưa khai" in w for w in a["warnings"])


# ------------------------------------------------------------------ đặc trưng chuẩn bị huấn luyện
def test_feature_row_has_fixed_columns_and_no_identity():
    row = applicant_feature_row(ctx(monthly_income=20_000_000, housing_status="RENT", monthly_rent=5_000_000,
                                    monthly_debt_payment=1_000_000, has_family=True, household_size=3, num_dependents=1,
                                    household_income_monthly=30_000_000, hometown="Huế", birth_year=1990))
    assert list(row) == APPLICANT_FEATURE_COLUMNS
    assert not any(k in row for k in ("hometown", "birth_year", "age"))
    assert row["housing_rent"] == 1.0 and row["housing_owned"] == 0.0
    assert row["income_household_ntd"] == pytest.approx(to_ntd(30_000_000, "VND"), rel=1e-4)
    assert is_complete(row)


def test_feature_row_missing_is_nan_not_zero():
    row = applicant_feature_row(ctx())
    assert math.isnan(row["income_personal_ntd"]) and math.isnan(row["housing_rent"])
    assert not is_complete(row)


# ------------------------------------------------------------------ đường dẫn đánh giá (CHỈ kiểm cơ chế bằng dữ liệu giả lập)
def _synthetic(n, planted):
    """Dữ liệu GIẢ LẬP chỉ để kiểm hàm chạy đúng. Không phải bằng chứng về thế giới thật."""
    import numpy as np
    import pandas as pd
    rng = np.random.default_rng(0)
    df = pd.DataFrame({
        "LIMIT_BAL": rng.integers(10_000, 300_000, n), "SEX": 1, "EDUCATION": 2, "MARRIAGE": 1, "AGE": rng.integers(21, 60, n),
        **{f"PAY_{i}": rng.integers(-1, 3, n) for i in range(1, 7)},
        **{f"BILL_AMT{i}": rng.integers(0, 90_000, n) for i in range(1, 7)},
        **{f"PAY_AMT{i}": rng.integers(0, 9_000, n) for i in range(1, 7)},
        "monthly_income": rng.integers(8, 60, n) * 1_000_000, "income_currency": "VND", "housing_status": "RENT",
        "monthly_rent": rng.integers(1, 15, n) * 1_000_000, "monthly_debt_payment": rng.integers(0, 10, n) * 1_000_000,
    })
    ratio = (df["monthly_rent"] + df["monthly_debt_payment"]) / df["monthly_income"]
    z = -1.5 + 0.4 * df["PAY_1"] + (6 * (ratio - ratio.mean()) if planted else 0)
    df["DEFAULT_OBSERVED"] = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    return df


def test_evaluate_refuses_small_data():
    import importlib.util
    import pathlib
    spec = importlib.util.spec_from_file_location("eval_app", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "evaluate_applicant_features.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    with pytest.raises(SystemExit):
        mod.evaluate(_synthetic(300, True))


def test_evaluate_detects_planted_signal_and_no_signal():
    import importlib.util
    import pathlib
    spec = importlib.util.spec_from_file_location("eval_app", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "evaluate_applicant_features.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    yes = mod.evaluate(_synthetic(4000, True))
    no = mod.evaluate(_synthetic(4000, False))
    assert yes["delta_auc"]["mean"] > 0.02 and yes["delta_auc"]["significant"]
    assert not (no["delta_auc"]["significant"] and no["delta_auc"]["mean"] > 0.02)


# ------------------------------------------------------------------ chuyển đổi Home Credit (dữ liệu GIẢ LẬP đúng định dạng cột Kaggle)
def _fake_home_credit(n, planted, seed=1):
    import numpy as np
    import pandas as pd
    rng = np.random.default_rng(seed)
    income = rng.integers(40_000, 400_000, n).astype(float)
    annuity = rng.integers(5_000, 60_000, n).astype(float)
    housing = rng.choice(["House / apartment", "Rented apartment", "With parents", "Municipal apartment"], n)
    z = -2.0 + (4.0 * (annuity / income - 0.15) if planted else 0) + 0.5 * (housing == "Rented apartment") * planted
    raw = pd.DataFrame({
        "TARGET": (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int),
        "NAME_CONTRACT_TYPE": rng.choice(["Cash loans", "Revolving loans"], n),
        "FLAG_OWN_CAR": rng.choice(["Y", "N"], n), "FLAG_OWN_REALTY": rng.choice(["Y", "N"], n),
        "CNT_CHILDREN": rng.integers(0, 6, n), "AMT_INCOME_TOTAL": income, "AMT_CREDIT": rng.integers(50_000, 900_000, n).astype(float),
        "AMT_ANNUITY": annuity, "AMT_GOODS_PRICE": rng.integers(50_000, 900_000, n).astype(float),
        "NAME_HOUSING_TYPE": housing, "DAYS_EMPLOYED": rng.choice([-100, -900, -4000, 365243], n),
        "OWN_CAR_AGE": rng.integers(0, 20, n).astype(float), "CNT_FAM_MEMBERS": rng.integers(1, 7, n).astype(float),
        "EXT_SOURCE_1": rng.random(n), "EXT_SOURCE_2": rng.random(n), "EXT_SOURCE_3": rng.random(n),
        **{f"AMT_REQ_CREDIT_BUREAU_{k}": rng.integers(0, 3, n).astype(float) for k in ("HOUR", "DAY", "WEEK", "MON", "QRT", "YEAR")},
    })
    return raw


def _prep():
    import importlib.util
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("prep_hc", root / "scripts" / "prepare_home_credit.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def test_home_credit_mapping_rules():
    prep = _prep()
    assert prep.housing_status("Rented apartment", "N") == "RENT"
    assert prep.housing_status("With parents", "Y") == "FAMILY"
    assert prep.housing_status("House / apartment", "Y") == "OWNED"
    assert prep.housing_status("House / apartment", "N") == "OTHER"
    f = prep.to_frame(_fake_home_credit(300, False))
    assert f["employment_months"].isna().sum() > 0                       # 365243 -> thiếu
    assert (f["num_dependents"] < f["household_size"]).all()             # đúng ràng buộc schema
    assert f.loc[f["owns_car"] == 0, "car_age_years"].isna().all()       # không có xe thì không có tuổi xe
    assert f["monthly_income"].iloc[0] == pytest.approx(_fake_home_credit(300, False)["AMT_INCOME_TOTAL"].iloc[0])


def test_home_credit_rows_pass_schema_validation():
    prep = _prep()
    import importlib.util
    import pathlib
    spec = importlib.util.spec_from_file_location("eval_app", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "evaluate_applicant_features.py")
    ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
    f = prep.to_frame(_fake_home_credit(400, False))
    app = ev.applicant_frame(f)          # ném lỗi nếu có dòng vi phạm ApplicantContext
    assert len(app) == 400 and not app["income_personal_ntd"].isna().any()


def test_home_credit_pipeline_detects_planted_signal_only():
    prep = _prep()
    import importlib.util
    import pathlib
    spec = importlib.util.spec_from_file_location("eval_app", pathlib.Path(__file__).resolve().parents[1] / "scripts" / "evaluate_applicant_features.py")
    ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
    yes = ev.evaluate_many(prep.to_frame(_fake_home_credit(4000, True)), prep.BASELINES)
    no = ev.evaluate_many(prep.to_frame(_fake_home_credit(4000, False)), prep.BASELINES)
    assert yes["baselines"]["no_external_score"]["delta_auc"]["significant"]
    assert yes["baselines"]["no_external_score"]["delta_auc"]["mean"] > 0.02
    assert not (no["baselines"]["no_external_score"]["delta_auc"]["significant"] and no["baselines"]["no_external_score"]["delta_auc"]["mean"] > 0.02)


# ---------------- V12c: phần mở rộng (lương 20tr, thuê 5tr, gia đình 5tr, thẻ 3tr, xe 3tr, vay ngoài 2tr)
def _example(**kw):
    base = dict(monthly_income=20e6, income_currency="VND", housing_status="RENT", monthly_rent=5e6,
                has_family=True, household_size=3, num_dependents=1, household_living_expense_monthly=5e6,
                monthly_card_payment=3e6, owns_car=True, car_financing="INSTALLMENT", monthly_car_payment=3e6,
                external_loans=[{"lender_type": "BANK", "outstanding_principal": 10e6, "monthly_payment": 2e6, "currency": "VND"}])
    base.update(kw)
    return ApplicantContext(**base)


def test_extension_example_numbers():
    from backend.services.affordability import assess_affordability
    a = assess_affordability(_example())
    assert abs(a["ratios"]["housing"] - 0.25) < 1e-9
    assert abs(a["ratios"]["dti"] - 0.25) < 1e-9          # thẻ 3tr + vay ngoài 2tr (xe tính riêng)
    assert abs(a["ratios"]["car"] - 0.15) < 1e-9
    assert abs(a["ratios"]["housing_car"] - 0.40) < 1e-9
    assert abs(a["residual_income"] - 2e6) < 1
    c = a["checks"]
    assert c["housing_ratio"] == "OK" and c["obligations_ratio"] == "HIGH"   # nhà 25% <= 28%; tổng nghĩa vụ 65% > 43%
    assert c["car_ratio"] == "OK" and c["dti"] == "OK"   # đúng 15% không vượt; nợ 25% <= 36%
    assert a["status"] == "HIGH"


def test_combine_bumps_one_level_and_caps():
    from backend.services.affordability import assess_affordability, combine_with_model
    a = assess_affordability(_example())
    c = combine_with_model({"level": 3, "label": "Trung bình"}, a)
    assert c["bumped"] and c["adjusted_level"] == 4 and c["model_level"] == 3 and c["reasons"]
    assert combine_with_model({"level": 5, "label": "x"}, a)["adjusted_level"] == 5
    ok = assess_affordability(_example(monthly_income=100e6))
    assert not combine_with_model({"level": 3, "label": "x"}, ok)["bumped"]


def test_car_and_date_validation():
    import pytest
    with pytest.raises(ValueError):
        ApplicantContext(owns_car=False, car_financing="INSTALLMENT")
    with pytest.raises(ValueError):
        ApplicantContext(owns_car=True, car_financing="OWNED_OUTRIGHT", monthly_car_payment=1)
    with pytest.raises(ValueError):
        ApplicantContext(last_loan_date="2999-01-01")


def test_each_threshold_triggers_alone():
    from backend.services.affordability import assess_affordability
    def chk(**kw):
        return assess_affordability(ApplicantContext(monthly_income=100.0, income_currency="NTD", **kw))["checks"]
    assert chk(housing_status="MORTGAGE", monthly_mortgage_payment=29)["housing_ratio"] == "HIGH"
    assert chk(housing_status="MORTGAGE", monthly_mortgage_payment=28)["housing_ratio"] == "OK"
    assert chk(owns_car=True, car_financing="INSTALLMENT", monthly_car_payment=16)["car_ratio"] == "HIGH"
    assert chk(housing_status="RENT", monthly_rent=28, owns_car=True, car_financing="INSTALLMENT", monthly_car_payment=16)["obligations_ratio"] == "HIGH"   # 44% > 43%
    assert chk(housing_status="RENT", monthly_rent=28, owns_car=True, car_financing="INSTALLMENT", monthly_car_payment=15)["obligations_ratio"] == "OK"   # đúng 43% không vượt
    assert chk(monthly_card_payment=37)["dti"] == "HIGH"
    assert chk(monthly_card_payment=36)["dti"] == "OK"


def test_pd_adjustment_matches_requested_examples_and_is_monotone():
    from src.scoring.credit_score import adjust_pd
    assert abs(adjust_pd(0.40) - 0.25) < 0.005  # hệ số mặc định 0,5: odds 0,667 -> 0,333 -> PD 0,25
    assert abs(adjust_pd(0.50) - 1 / 3) < 0.005
    xs = [i / 100 for i in range(1, 100)]
    ys = [adjust_pd(x) for x in xs]
    assert all(a < b for a, b in zip(ys, ys[1:])) and all(y < x for x, y in zip(xs, ys))


# ---------------- V20: model 2 + gộp log-odds
def test_model2_features_and_combine():
    import math
    from backend.services import model2_service as m2
    from backend.services.affordability import assess_affordability
    c = ApplicantContext(monthly_income=100.0, income_currency="NTD", housing_status="RENT", monthly_rent=10,
                         monthly_card_payment=10, owns_car=False)
    aff = assess_affordability(c)
    r = m2.combine_pd(0.10, aff, c)
    assert r["used"] and 0 < r["pd2"] < 1 and abs(r["shift_logit"]) <= m2.MAX_SHIFT
    assert abs(r["completeness"] - 1.0) < 1e-9
    # thiếu thu nhập -> không chạy model 2, PD cuối = PD1
    c2 = ApplicantContext(housing_status="RENT", monthly_rent=10)
    r2 = m2.combine_pd(0.10, assess_affordability(c2), c2)
    assert not r2["used"] and r2["pd_final"] == 0.10
    # không có thông tin bổ sung
    assert m2.combine_pd(0.10, None, None)["pd_final"] == 0.10


def test_model2_weight_scales_with_completeness():
    from backend.services import model2_service as m2
    from backend.services.affordability import assess_affordability
    full = ApplicantContext(monthly_income=100.0, income_currency="NTD", housing_status="RENT", monthly_rent=10,
                            monthly_card_payment=60, owns_car=True)
    part = ApplicantContext(monthly_income=100.0, income_currency="NTD", monthly_card_payment=60)
    rf = m2.combine_pd(0.10, assess_affordability(full), full)
    rp = m2.combine_pd(0.10, assess_affordability(part), part)
    assert rp["completeness"] < rf["completeness"]


def test_segment_labels_from_real_report():
    import json, pathlib
    from backend.services.segment_labels import label_clusters
    f = pathlib.Path("outputs/segmentation/pca_vs_raw.json")
    if not f.exists():
        import pytest; pytest.skip("chưa có báo cáo phân khúc")
    cl = json.loads(f.read_text(encoding="utf-8"))["spaces"]["pca"]["clusters"]
    lab = label_clusters(cl)
    assert sorted(v["rank"] for v in lab.values()) == list(range(1, len(cl) + 1))
    worst = max(cl, key=lambda c: c["default_rate"])
    assert lab[worst["id"]]["rank"] == len(cl) and "cao" in lab[worst["id"]]["name"]
    assert all("hồ sơ" in v["description"] for v in lab.values())


def test_model2_derived_features_shape_and_old_artifact_columns():
    from src.features.model2_features import BASE_FEATURES, DERIVED_FEATURES, FEATURES, build_features
    X = build_features([3000], [900], ["RENT"], [1.0], [3], [1], [6], [2], [4])
    assert list(X.columns) == FEATURES and FEATURES[:len(BASE_FEATURES)] == BASE_FEATURES
    assert X["debt_x_rent"].iloc[0] == pytest.approx(0.3) and X["short_tenure"].iloc[0] == 1.0
    assert set(DERIVED_FEATURES) <= set(X.columns)
    assert not {"AGE", "birth_year", "household_income"} & set(FEATURES)   # không dùng tuổi, không dùng thu nhập hộ
