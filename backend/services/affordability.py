"""
Khả năng chi trả (affordability) từ thông tin tự khai: thu nhập cá nhân/hộ gia đình, nhà ở
(sở hữu / thuê / trả góp), nghĩa vụ nợ.

QUAN TRỌNG — đây KHÔNG phải xác suất vỡ nợ và KHÔNG chỉnh PD của mô hình:
  * Bộ UCI (Đài Loan 2005) không có các biến này nên không thể học hệ số từ dữ liệu; thêm một hệ số
    tuỳ ý vào PD sẽ là bịa số. PD vẫn do model active quyết định (cùng nguyên tắc ở V9).
  * Kết quả là CHỈ SỐ GÁNH NẶNG CHI TRẢ minh bạch, tính bằng phép chia đơn giản, kèm ngưỡng
    tham khảo cấu hình được. Ngưỡng lấy theo quy ước phổ biến (quy tắc 28/36, trần 43%,
    thu nhập còn lại tối thiểu mỗi người), KHÔNG phải quy định pháp lý Việt Nam; nên hiệu chỉnh theo chính sách của tổ chức.
  * Dữ liệu tự khai, chưa xác minh.

Hàm thuần (không DB, không model) nên kiểm thử được độc lập.
"""
from __future__ import annotations

import math
from datetime import date

from backend.api.schemas.customer import ApplicantContext
from backend.services.external_debt_summary import VND_PER_UNIT, to_ntd

THRESHOLDS = {
    # Chuẩn tham khảo quốc tế/ngân hàng, KHÔNG phải quy định pháp lý Việt Nam; chỉnh theo chính sách của tổ chức.
    "housing_max": 0.28,        # tiền nhà (thuê/trả góp) / thu nhập: ngưỡng "front-end" của quy tắc 28/36
    "debt_max": 0.36,           # nợ thẻ/ngân hàng/tín dụng khác/vay ngoài (không gồm nhà, xe) / thu nhập (VPBank: dưới 36% là tốt)
    "obligation_max": 0.43,     # tổng nhà + xe + nợ / thu nhập: trên 43% ngân hàng thường yêu cầu bổ sung hồ sơ (QM, VPBank)
    "car_max": 0.15,            # tiền góp xe / thu nhập: ngưỡng nội bộ của đề tài, không có chuẩn công bố
    "min_living_per_member_vnd": 2_000_000,   # thu nhập còn lại tối thiểu mỗi người/tháng (chuẩn nghèo đa chiều thành thị)
    "volatility_warn": 0.25,    # hệ số biến thiên thu nhập 6 tháng
    "volatility_high": 0.40,
    "residual_warn": 0.20,      # phần còn lại sau mọi khoản chi / thu nhập: dưới mức này là mỏng
    "residual_high": 0.10,
    "recent_loan_months": 3,    # vay gần nhất trong vòng N tháng -> cảnh báo
    "refusals_warn": 2,         # số lần từng bị từ chối vay
}
SOURCE = "SELF_REPORTED_UNVERIFIED"


def from_ntd(amount_ntd: float, currency: str) -> float:
    """Ngược của to_ntd, để trả số tiền theo đồng tiền người dùng đã nhập."""
    return float(amount_ntd) if currency == "NTD" else float(amount_ntd) * VND_PER_UNIT["NTD"] / VND_PER_UNIT[currency]


def _ntd(value, currency):
    return None if value is None else to_ntd(float(value), currency)


def _level(ratio: float | None, warn: float, high: float) -> str | None:
    if ratio is None:
        return None
    return "HIGH" if ratio >= high else "WARN" if ratio >= warn else "OK"


def _months_since(iso: str | None, today: date | None = None) -> int | None:
    if not iso:
        return None
    try:
        d = date.fromisoformat(iso)
    except ValueError:
        return None
    t = today or date.today()
    return max(0, (t.year - d.year) * 12 + (t.month - d.month) - (1 if t.day < d.day else 0))


def _income_basis(ctx: ApplicantContext):
    """Thu nhập cá nhân/tháng: trung bình lịch sử 6 tháng nếu có, không thì thu nhập khai; cộng thu nhập khác."""
    hist = [x for x in (ctx.income_history_6m or []) if x is not None]
    base = sum(hist) / len(hist) if hist else ctx.monthly_income
    cv = None
    if len(hist) >= 2:
        mean = sum(hist) / len(hist)
        if mean > 0:
            cv = math.sqrt(sum((v - mean) ** 2 for v in hist) / len(hist)) / mean
    personal = None if base is None and ctx.other_income_monthly is None else (base or 0.0) + (ctx.other_income_monthly or 0.0)
    return personal, cv, len(hist)


def assess_affordability(ctx: ApplicantContext) -> dict:
    cur = ctx.income_currency
    warnings: list[str] = []
    missing: list[str] = []

    personal, cv, n_hist = _income_basis(ctx)
    if personal is None:
        missing.append("thu nhập cá nhân mỗi tháng")
    if ctx.monthly_revenue is not None and ctx.monthly_income is None and not ctx.income_history_6m:
        warnings.append("Chỉ có doanh thu kinh doanh: doanh thu chưa trừ chi phí nên không được coi là thu nhập. Hãy nhập thu nhập ròng.")

    # --- Thu nhập hộ gia đình
    household = None
    household_source = None
    if ctx.household_income_monthly is not None:
        household, household_source = ctx.household_income_monthly, "KHAI_TRỰC_TIẾP"
        if personal is not None and household + 1e-9 < personal:
            warnings.append("Thu nhập hộ gia đình thấp hơn thu nhập cá nhân: kiểm tra lại (hộ gia đình phải gồm cả bản thân).")
    elif personal is not None and ctx.spouse_income_monthly is not None:
        household, household_source = personal + ctx.spouse_income_monthly, "CÁ_NHÂN_CỘNG_VỢ_CHỒNG"
    if ctx.has_family and household is None:
        missing.append("thu nhập cả hộ gia đình")

    # --- Nghĩa vụ hàng tháng (đều quy đổi NT$ để cộng được)
    housing = None
    if ctx.housing_status == "RENT":
        housing = ctx.monthly_rent
        if housing is None:
            missing.append("tiền thuê nhà mỗi tháng")
    elif ctx.housing_status == "MORTGAGE":
        housing = ctx.monthly_mortgage_payment
        if housing is None:
            missing.append("khoản trả góp nhà mỗi tháng")
    elif ctx.housing_status in ("OWNED", "FAMILY"):
        housing = 0.0
    elif ctx.housing_status is None:
        missing.append("tình trạng nhà ở")

    ext_payment, ext_complete = 0.0, True
    for loan in ctx.external_loans:
        if loan.monthly_payment is None:
            ext_complete = False
        else:
            ext_payment += to_ntd(loan.monthly_payment, loan.currency)
    own_debt = _ntd(ctx.monthly_debt_payment, cur)
    card_pay = _ntd(ctx.monthly_card_payment, cur)
    car_pay = _ntd(ctx.monthly_car_payment, cur)
    if ctx.owns_car and ctx.car_financing == "INSTALLMENT" and car_pay is None:
        missing.append("tiền góp xe mỗi tháng")
    parts = [own_debt, card_pay, car_pay]
    debt_ntd = None
    if any(x is not None for x in parts) or ctx.external_loans:
        debt_ntd = sum(x or 0.0 for x in parts) + ext_payment
        if not ext_complete:
            warnings.append("Có khoản vay ngoài chưa khai số tiền trả mỗi tháng: tổng nghĩa vụ nợ có thể bị thấp hơn thực tế.")
        if own_debt is not None and (ctx.external_loans or card_pay is not None or car_pay is not None):
            warnings.append("Đang cộng 'Khoản trả nợ mỗi tháng' với thẻ/xe/vay ngoài; nếu trùng nhau thì nghĩa vụ nợ bị tính trùng.")
    else:
        missing.append("khoản trả nợ mỗi tháng")
    living = _ntd(ctx.household_living_expense_monthly, cur)

    personal_n, household_n, housing_n = _ntd(personal, cur), _ntd(household, cur), _ntd(housing, cur)

    # --- Cơ sở thu nhập để chia: hộ gia đình nếu có chung chi tiêu và có số liệu, không thì cá nhân
    use_household = bool(ctx.has_family) and household_n is not None
    basis_n = household_n if use_household else personal_n
    basis_name = "HỘ_GIA_ĐÌNH" if use_household else "CÁ_NHÂN"

    def ratio(num):
        return None if num is None or not basis_n or basis_n <= 0 else num / basis_n

    housing_ratio = ratio(housing_n)
    car_ratio = ratio(car_pay)
    housing_car_ratio = ratio(None if housing_n is None and car_pay is None else (housing_n or 0.0) + (car_pay or 0.0))
    debt_only = None if debt_ntd is None else debt_ntd - (car_pay or 0.0)   # nợ không gồm xe (xe có ngưỡng riêng)
    dti = ratio(debt_only)
    living_ratio = ratio(living)
    obligations = None if (housing_n is None and debt_ntd is None) else (housing_n or 0.0) + (debt_ntd or 0.0)
    obligation_ratio = ratio(obligations)
    # Tổng chi cố định hàng tháng = nhà ở + nợ + chi phí gia đình/con cái
    outflow = None if obligations is None else obligations + (living or 0.0)
    outflow_ratio = ratio(outflow)
    residual_n = None if basis_n is None or outflow is None else basis_n - outflow
    residual_share = None if residual_n is None or not basis_n or basis_n <= 0 else residual_n / basis_n
    per_member_n = None
    if residual_n is not None and ctx.household_size:
        per_member_n = residual_n / ctx.household_size
    months_last = _months_since(ctx.last_loan_date)
    breakdown = []
    if basis_n and basis_n > 0:
        for key, label, v in (("housing", "Nhà ở", housing_n), ("family", "Gia đình/con cái", living),
                              ("card", "Thẻ/tín dụng", card_pay), ("car", "Xe", car_pay),
                              ("external", "Vay ngoài", ext_payment if ctx.external_loans else None),
                              ("other_debt", "Nợ khác", own_debt)):
            if v:
                breakdown.append({"key": key, "label": label, "amount": round(from_ntd(v, cur), 2), "share": v / basis_n})
        if residual_n is not None:
            breakdown.append({"key": "residual", "label": "Còn lại", "amount": round(from_ntd(residual_n, cur), 2),
                              "share": residual_n / basis_n})
    dependency = (ctx.num_dependents / ctx.household_size) if ctx.household_size and ctx.num_dependents is not None else None

    t = THRESHOLDS
    def over(r, mx):
        return None if r is None else "HIGH" if round(r, 9) > mx else "OK"

    checks = {
        "housing_ratio": over(housing_ratio, t["housing_max"]),
        "car_ratio": over(car_ratio, t["car_max"]),
        "obligations_ratio": over(obligation_ratio, t["obligation_max"]),
        "dti": over(dti, t["debt_max"]),
        "residual_per_member": (None if per_member_n is None else
                                "HIGH" if per_member_n < to_ntd(t["min_living_per_member_vnd"], "VND") else "OK"),
        "income_volatility": _level(cv, t["volatility_warn"], t["volatility_high"]),
        "recent_loan": (None if months_last is None else "WARN" if months_last <= t["recent_loan_months"] else "OK"),
        "prior_refusals": (None if ctx.prior_loan_refusals is None else
                           "WARN" if ctx.prior_loan_refusals >= t["refusals_warn"] else "OK"),
    }
    levels = [v for v in checks.values() if v]
    negative_residual = residual_n is not None and residual_n < 0
    if basis_n is None or basis_n <= 0 or outflow is None:
        status = "INSUFFICIENT_DATA"
    elif negative_residual or "HIGH" in levels:
        status = "HIGH"
    elif "WARN" in levels:
        status = "MODERATE"
    else:
        status = "LOW"

    def out(v):  # trả số theo đồng tiền người dùng nhập
        return None if v is None else round(from_ntd(v, cur), 2)

    return {
        "status": status,                       # mức GÁNH NẶNG chi trả, không phải mức rủi ro vỡ nợ
        "income_basis": basis_name if basis_n is not None else None,
        "currency": cur,
        "personal_income": out(personal_n),
        "household_income": out(household_n),
        "household_income_source": household_source,
        "housing_cost": out(housing_n),
        "debt_payment": out(debt_ntd),
        "obligations_total": out(obligations),
        "residual_income": out(residual_n),
        "residual_per_member": out(per_member_n),
        "living_expense": out(living),
        "outflow_total": out(outflow),
        "breakdown": breakdown,
        "months_since_last_loan": months_last,
        "prior_loan_refusals": ctx.prior_loan_refusals,
        "ratios": {
            "housing": housing_ratio, "dti": dti, "obligations": obligation_ratio,
            "outflow": outflow_ratio, "residual_share": residual_share,
            "car": car_ratio, "housing_car": housing_car_ratio, "living": living_ratio,
            "dependency": dependency, "income_cv": cv,
        },
        "checks": checks,
        "thresholds": t,
        "income_months_used": n_hist,
        "missing": missing,
        "warnings": warnings,
        "source": SOURCE,
        "affects_model_pd": False,
        "note": ("Chỉ số tham khảo từ thông tin tự khai, chưa xác minh; KHÔNG ảnh hưởng PD của mô hình. "
                 "Ngưỡng theo quy ước 28/36/43 và mức sống tối thiểu, không phải quy định pháp lý Việt Nam."),
    }


def combine_with_model(model_risk: dict, aff: dict) -> dict:
    """
    Lớp CHÍNH SÁCH (không học từ dữ liệu): nếu gánh nặng chi trả CAO thì nâng mức rủi ro của model lên 1 bậc
    (tối đa 5). PD và mức của model GIỮ NGUYÊN; chỉ thêm mức đã điều chỉnh, kèm lý do để người duyệt kiểm tra.
    """
    from src.config import RISK_LEVEL_THRESHOLDS
    labels = {lv: lab for _lo, _hi, lv, lab in RISK_LEVEL_THRESHOLDS}
    top = max(labels)
    base = int(model_risk["level"])
    reasons = []
    if aff.get("status") == "HIGH":
        c = aff.get("checks", {})
        names = {"housing_ratio": "tiền nhà vượt 28% thu nhập", "car_ratio": "tiền góp xe vượt 15% thu nhập",
                 "obligations_ratio": "tổng nhà + xe + nợ vượt 43% thu nhập", "dti": "trả nợ vượt 36% thu nhập",
                 "residual_per_member": "thu nhập còn lại mỗi người dưới mức sống tối thiểu"}
        reasons = [names[k] for k in names if c.get(k) == "HIGH"]
        if (aff.get("residual_income") or 0) < 0:
            reasons.append("chi tiêu hàng tháng vượt thu nhập")
    bumped = bool(reasons) and base < top
    adj = base + 1 if bumped else base
    return {
        "model_level": base, "model_label": labels.get(base, model_risk.get("label")),
        "adjusted_level": adj, "adjusted_label": labels[adj],
        "bumped": bumped, "reasons": reasons,
        "rule": "vượt bất kỳ ngưỡng (nhà 28%, xe 15%, nợ 36%, tổng nghĩa vụ 43%, còn lại/người dưới mức tối thiểu) -> +1 bậc (tối đa mức 5)",
        "note": "Quy tắc chính sách cấu hình được, không học từ dữ liệu; PD của model không đổi.",
    }
