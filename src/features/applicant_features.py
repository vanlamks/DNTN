"""
Đặc trưng từ thông tin người vay (thu nhập, nhà ở, hộ gia đình) — CHUẨN BỊ cho lần huấn luyện sau.

Hiện chưa có dữ liệu vỡ nợ thật chứa các biến này (UCI không có) nên KHÔNG dùng trong model đang phục vụ.
Module này cố định tên cột và cách tính để khi có bộ dữ liệu có nhãn (xem docs/V12_APPLICANT_FEATURES.md)
thì huấn luyện/giải thích dùng đúng định nghĩa mà web đang thu thập, không phải làm lại từ đầu.

Quy ước: mọi số tiền quy về NT$ (cùng đơn vị với UCI) bằng to_ntd; thiếu dữ liệu -> NaN (để mô hình
dạng cây tự xử lý, hoặc impute bằng median của TẬP TRAIN — không dùng thống kê của tập test).
KHÔNG đưa vào: tên, số điện thoại, quê quán, năm sinh/tuổi riêng (tránh thiên lệch và rò định danh).
"""
from __future__ import annotations

import math

from backend.api.schemas.customer import ApplicantContext
from backend.services.affordability import assess_affordability
from backend.services.external_debt_summary import to_ntd

NAN = float("nan")
HOUSING_LEVELS = ("OWNED", "MORTGAGE", "RENT", "FAMILY", "OTHER")

APPLICANT_FEATURE_COLUMNS = [
    "income_personal_ntd", "income_household_ntd", "income_cv_6m", "employment_months",
    "housing_cost_ntd", "debt_payment_ntd", "residual_income_ntd", "residual_per_member_ntd",
    "housing_ratio", "dti", "obligation_ratio", "dependency_ratio",
    "household_size", "num_dependents", "has_family", "num_active_loans",
    "owns_car", "car_age_years", "credit_enquiries_12m", "prior_loan_refusals",
    *[f"housing_{h.lower()}" for h in HOUSING_LEVELS],
]


def _num(x):
    return NAN if x is None else float(x)


def applicant_feature_row(ctx: ApplicantContext) -> dict[str, float]:
    a = assess_affordability(ctx)
    cur = ctx.income_currency
    ntd = lambda v: NAN if v is None else to_ntd(v, cur)  # noqa: E731  (a[...] đang theo đồng tiền khai)
    r = a["ratios"]
    row = {
        "income_personal_ntd": ntd(a["personal_income"]),
        "income_household_ntd": ntd(a["household_income"]),
        "income_cv_6m": _num(r["income_cv"]),
        "employment_months": _num(ctx.employment_months),
        "housing_cost_ntd": ntd(a["housing_cost"]),
        "debt_payment_ntd": ntd(a["debt_payment"]),
        "residual_income_ntd": ntd(a["residual_income"]),
        "residual_per_member_ntd": ntd(a["residual_per_member"]),
        "housing_ratio": _num(r["housing"]), "dti": _num(r["dti"]),
        "obligation_ratio": _num(r["obligations"]), "dependency_ratio": _num(r["dependency"]),
        "household_size": _num(ctx.household_size), "num_dependents": _num(ctx.num_dependents),
        "has_family": NAN if ctx.has_family is None else float(ctx.has_family),
        "num_active_loans": _num(ctx.num_active_loans),
        "owns_car": NAN if ctx.owns_car is None else float(ctx.owns_car),
        "car_age_years": _num(ctx.car_age_years),
        "credit_enquiries_12m": _num(ctx.credit_enquiries_12m),
        "prior_loan_refusals": _num(ctx.prior_loan_refusals),
    }
    for h in HOUSING_LEVELS:
        row[f"housing_{h.lower()}"] = NAN if ctx.housing_status is None else float(ctx.housing_status == h)
    assert list(row) == APPLICANT_FEATURE_COLUMNS
    return row


def is_complete(row: dict[str, float], min_present: int = 8) -> bool:
    """Đủ dữ liệu để đưa vào tập huấn luyện? (tối thiểu min_present cột không rỗng)"""
    return sum(not math.isnan(v) for v in row.values()) >= min_present
