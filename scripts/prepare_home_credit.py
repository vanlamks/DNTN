"""
Chuyển application_train.csv của Kaggle "Home Credit Default Risk" sang đúng tên cột mà web đang thu thập
(ApplicantContext), để dùng chung `applicant_feature_row` cho cả huấn luyện lẫn phục vụ.

Cơ sở: bảng mô tả cột HomeCredit_columns_description.csv. TARGET = 1: khách có khó khăn thanh toán
(trễ quá X ngày ở ít nhất 1 trong Y kỳ đầu của khoản vay) — nhãn quan sát SAU ngày nộp đơn.

Giả định (ghi rõ vì ảnh hưởng đến cách đọc kết quả):
  * Bảng mô tả không nói đơn vị thời gian của AMT_INCOME_TOTAL. Trên dữ liệu thật, AMT_ANNUITY / AMT_INCOME_TOTAL
    có trung vị ~0,17; nếu coi thu nhập là NĂM rồi chia 12 thì khoản trả gấp ~2 lần thu nhập tháng (vô lý), nên
    ở đây coi thu nhập và khoản trả CÙNG kỳ: monthly_income = AMT_INCOME_TOTAL, monthly_debt_payment = AMT_ANNUITY.
    Đơn vị tuyệt đối không rõ => KHÔNG đọc các ngưỡng DTI/residual của web trên dữ liệu này, chỉ dùng để đo AUC.
  * Không có tiền thuê nhà, thu nhập cả hộ -> để trống (NaN), KHÔNG bịa.
  * Tiền tệ không rõ -> income_currency = NTD chỉ để khỏi quy đổi; tỷ số không phụ thuộc đơn vị.
  * DAYS_EMPLOYED = 365243 là mã "không đi làm/hưu trí" -> coi là thiếu.
KHÔNG dùng: CODE_GENDER, DAYS_BIRTH (tuổi), vùng, cờ giấy tờ, thông tin toà nhà, social circle
(dễ thiên lệch/proxy và người dùng web không có để nhập).

Baseline A đặt ở BASELINES: không có đặc trưng người vay; "with_ext" thêm điểm tín dụng bên ngoài EXT_SOURCE_1..3
(rất mạnh, nên báo cả hai để thấy phần cộng thêm khi KHÔNG có điểm ngoài).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

HOUSING_MAP = {"Rented apartment": "RENT", "With parents": "FAMILY",
               "Municipal apartment": "OTHER", "Office apartment": "OTHER", "Co-op apartment": "OTHER"}
BASE_COLS = ["AMT_CREDIT", "AMT_GOODS_PRICE", "CONTRACT_REVOLVING",
             "AMT_REQ_CREDIT_BUREAU_HOUR", "AMT_REQ_CREDIT_BUREAU_DAY", "AMT_REQ_CREDIT_BUREAU_WEEK",
             "AMT_REQ_CREDIT_BUREAU_MON", "AMT_REQ_CREDIT_BUREAU_QRT", "AMT_REQ_CREDIT_BUREAU_YEAR"]
EXT = ["EXT_SOURCE_1", "EXT_SOURCE_2", "EXT_SOURCE_3"]
BASELINES = {"no_external_score": BASE_COLS, "with_external_score": BASE_COLS + EXT}
USECOLS = ["TARGET", "NAME_CONTRACT_TYPE", "FLAG_OWN_CAR", "FLAG_OWN_REALTY", "CNT_CHILDREN", "AMT_INCOME_TOTAL",
           "AMT_CREDIT", "AMT_ANNUITY", "AMT_GOODS_PRICE", "NAME_HOUSING_TYPE", "DAYS_EMPLOYED", "OWN_CAR_AGE",
           "CNT_FAM_MEMBERS", *EXT, "AMT_REQ_CREDIT_BUREAU_HOUR", "AMT_REQ_CREDIT_BUREAU_DAY",
           "AMT_REQ_CREDIT_BUREAU_WEEK", "AMT_REQ_CREDIT_BUREAU_MON", "AMT_REQ_CREDIT_BUREAU_QRT",
           "AMT_REQ_CREDIT_BUREAU_YEAR"]


def housing_status(housing_type, own_realty):
    if housing_type == "House / apartment":
        return "OWNED" if own_realty == "Y" else "OTHER"
    return HOUSING_MAP.get(housing_type, "OTHER")


def to_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """application_train -> bảng gồm cột baseline + cột khai báo (tên như ApplicantContext) + DEFAULT_OBSERVED."""
    r = raw.reset_index(drop=True)
    out = pd.DataFrame(index=r.index)
    out["DEFAULT_OBSERVED"] = r["TARGET"].astype(int)
    for c in BASE_COLS[:2] + EXT + BASE_COLS[3:]:
        out[c] = r[c].astype(float)
    out["CONTRACT_REVOLVING"] = (r["NAME_CONTRACT_TYPE"] == "Revolving loans").astype(float)
    out["monthly_income"] = r["AMT_INCOME_TOTAL"].astype(float)
    out["monthly_debt_payment"] = r["AMT_ANNUITY"].astype(float)
    out["income_currency"] = "NTD"
    out["housing_status"] = [housing_status(h, o) for h, o in zip(r["NAME_HOUSING_TYPE"], r["FLAG_OWN_REALTY"])]
    fam = r["CNT_FAM_MEMBERS"].astype(float)
    kids = r["CNT_CHILDREN"].astype(float)
    out["household_size"] = fam.clip(lower=1, upper=30)
    out["has_family"] = (fam > 1).astype(float)
    # ràng buộc của schema: người phụ thuộc < quy mô hộ
    out["num_dependents"] = np.minimum(kids, out["household_size"] - 1).clip(lower=0)
    emp = r["DAYS_EMPLOYED"].astype(float).where(lambda x: x != 365243)
    out["employment_months"] = (-emp / 30.4).clip(lower=0, upper=1000).round()  # schema: số nguyên
    out["owns_car"] = (r["FLAG_OWN_CAR"] == "Y").astype(float)
    out["car_age_years"] = r["OWN_CAR_AGE"].astype(float).where(out["owns_car"] == 1).clip(0, 60)
    enq = r[["AMT_REQ_CREDIT_BUREAU_QRT", "AMT_REQ_CREDIT_BUREAU_YEAR", "AMT_REQ_CREDIT_BUREAU_MON",
             "AMT_REQ_CREDIT_BUREAU_WEEK", "AMT_REQ_CREDIT_BUREAU_DAY", "AMT_REQ_CREDIT_BUREAU_HOUR"]]
    out["credit_enquiries_12m"] = enq.sum(axis=1, min_count=1).clip(upper=200).round()
    # Mỗi giá trị đã có thể là NaN (không biết) -> to_frame giữ NaN; applicant_frame chuyển NaN thành None
    # cho các trường kiểu bool: has_family/owns_car là 0/1 -> cần đổi về bool khi dựng ApplicantContext
    return out


def load_application_train(path: str, nrows: int | None = None) -> pd.DataFrame:
    """Đọc application_train dạng .csv hoặc .parquet (bản Hugging Face; cần pyarrow trên máy bạn)."""
    if str(path).endswith(".parquet"):
        raw = pd.read_parquet(path, columns=USECOLS)
        return to_frame(raw.head(nrows) if nrows else raw)
    return to_frame(pd.read_csv(path, usecols=USECOLS, nrows=nrows))
