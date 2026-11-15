"""
Đặc trưng của MODEL 2 (bổ trợ model 1). Chỉ dùng biến CÓ ở cả Home Credit (để học) lẫn form web (để phục vụ):
  debt_ratio        = trả nợ mỗi tháng / thu nhập        (Home Credit: AMT_ANNUITY / AMT_INCOME_TOTAL)
  housing_*         = nhà sở hữu / thuê / ở cùng gia đình / khác (nhà trả góp quy về sở hữu: Home Credit không có loại này)
  owns_car          = có ô tô
  household_size, dependents_ratio
  employment_years  = số năm làm việc hiện tại (Home Credit: DAYS_EMPLOYED; 365243 = không đi làm -> thiếu)
  credit_enquiries_12m = số lần tổ chức tín dụng tra cứu trong 12 tháng (tổng các cột AMT_REQ_CREDIT_BUREAU_*)
  car_age_years     = tuổi xe (chỉ khi có xe)
V21: thêm 3 biến cuối (có ở cả form web lẫn Home Credit). AUC hold-out trung bình 3 seed tăng từ ~0,554 lên ~0,614,
trong đó thời gian làm việc đóng góp phần lớn. Artifact cũ chỉ có 8 biến vẫn chạy được: dịch vụ lọc cột theo meta["features"].
KHÔNG dùng thu nhập tuyệt đối (đơn vị/tiền tệ của Home Credit không rõ), không dùng PCA (ít biến, cần giải thích được).
Tiền thuê nhà, tiền góp xe, chi phí gia đình, số lần bị từ chối, ngày vay gần nhất KHÔNG có trong Home Credit nên model 2
không học được; các mục đó chỉ do quy tắc ngưỡng chính sách xử lý.
Thiếu dữ liệu -> NaN (cây quyết định tự xử lý).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BASE_FEATURES = ["debt_ratio", "housing_owned", "housing_rent", "housing_family", "housing_other",
                 "owns_car", "household_size", "dependents_ratio",
                 "employment_years", "credit_enquiries_12m", "car_age_years"]
# V22: đặc trưng phát sinh, chỉ tính từ các biến cá nhân ở trên (không dùng thu nhập/nợ cả hộ, không dùng tuổi)
DERIVED_FEATURES = ["debt_x_dependents", "debt_x_rent", "short_tenure", "enquiries_per_year_employed", "assets_count"]
FEATURES = BASE_FEATURES + DERIVED_FEATURES
# các nhóm thông tin dùng để tính ĐỘ ĐẦY ĐỦ của hồ sơ
KEY_GROUPS = {"debt": ["debt_ratio"], "housing": ["housing_owned"], "car": ["owns_car"]}


def build_features(income, debt, housing, owns_car, household_size, num_dependents,
                   employment_months=None, enquiries_12m=None, car_age_years=None) -> pd.DataFrame:
    """Các đầu vào là Series/mảng cùng độ dài; housing là chuỗi (OWNED/MORTGAGE/RENT/FAMILY/OTHER) hoặc None."""
    inc = pd.Series(income, dtype=float).reset_index(drop=True)
    n = len(inc)
    debt = pd.Series(debt, dtype=float).reset_index(drop=True)
    hs = pd.Series(housing, dtype=object).reset_index(drop=True).replace({"MORTGAGE": "OWNED"})
    hh = pd.Series(household_size, dtype=float).reset_index(drop=True)
    dep = pd.Series(num_dependents, dtype=float).reset_index(drop=True)
    ok_inc = inc > 0
    out = pd.DataFrame(index=range(n))
    out["debt_ratio"] = (debt / inc).where(ok_inc).clip(0, 5)
    known = hs.notna()
    for name, code in (("housing_owned", "OWNED"), ("housing_rent", "RENT"), ("housing_family", "FAMILY"), ("housing_other", "OTHER")):
        out[name] = (hs == code).astype(float).where(known)
    out["owns_car"] = pd.Series(owns_car, dtype=float).reset_index(drop=True)
    out["household_size"] = hh.clip(1, 30)
    out["dependents_ratio"] = (dep / hh).where(hh > 0).clip(0, 1)
    nan = pd.Series([np.nan] * n, dtype=float)
    emp = nan if employment_months is None else pd.Series(employment_months, dtype=float).reset_index(drop=True)
    enq = nan if enquiries_12m is None else pd.Series(enquiries_12m, dtype=float).reset_index(drop=True)
    car = nan if car_age_years is None else pd.Series(car_age_years, dtype=float).reset_index(drop=True)
    out["employment_years"] = (emp / 12).clip(0, 60)
    out["credit_enquiries_12m"] = enq.clip(0, 200)
    out["car_age_years"] = car.clip(0, 60)
    # --- đặc trưng phát sinh (NaN lan truyền khi thiếu đầu vào, cây quyết định tự xử lý)
    out["debt_x_dependents"] = out["debt_ratio"] * out["dependents_ratio"]
    out["debt_x_rent"] = out["debt_ratio"] * out["housing_rent"]
    out["short_tenure"] = (out["employment_years"] < 1).astype(float).where(out["employment_years"].notna())
    out["enquiries_per_year_employed"] = out["credit_enquiries_12m"] / (out["employment_years"] + 1)
    out["assets_count"] = out["housing_owned"] + out["owns_car"]
    return out[FEATURES]


def completeness(row: pd.Series) -> float:
    present = sum(not row[cols].isna().any() for cols in KEY_GROUPS.values())
    return present / len(KEY_GROUPS)
