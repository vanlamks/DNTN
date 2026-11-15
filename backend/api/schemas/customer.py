"""Pydantic schema cho input khách hàng — khớp với 23 biến gốc UCI dataset."""
from pydantic import BaseModel, Field, ConfigDict, model_validator
import math


class CustomerInput(BaseModel):
    LIMIT_BAL: float = Field(..., gt=0, le=1000000, description="Hạn mức tín dụng")
    SEX: int = Field(..., ge=1, le=2, description="1=Nam, 2=Nữ")
    EDUCATION: int = Field(..., ge=1, le=4, description="1=Sau ĐH, 2=ĐH, 3=THPT, 4=Khác")
    MARRIAGE: int = Field(..., ge=1, le=3, description="1=Kết hôn, 2=Độc thân, 3=Khác")
    AGE: int = Field(..., ge=18, le=100)

    PAY_1: int = Field(..., ge=-2, le=9)
    PAY_2: int = Field(..., ge=-2, le=9)
    PAY_3: int = Field(..., ge=-2, le=9)
    PAY_4: int = Field(..., ge=-2, le=9)
    PAY_5: int = Field(..., ge=-2, le=9)
    PAY_6: int = Field(..., ge=-2, le=9)

    BILL_AMT1: float = Field(..., ge=-1000000, le=2000000)
    BILL_AMT2: float = Field(..., ge=-1000000, le=2000000)
    BILL_AMT3: float = Field(..., ge=-1000000, le=2000000)
    BILL_AMT4: float = Field(..., ge=-1000000, le=2000000)
    BILL_AMT5: float = Field(..., ge=-1000000, le=2000000)
    BILL_AMT6: float = Field(..., ge=-1000000, le=2000000)

    PAY_AMT1: float = Field(..., ge=0, le=2000000)
    PAY_AMT2: float = Field(..., ge=0, le=2000000)
    PAY_AMT3: float = Field(..., ge=0, le=2000000)
    PAY_AMT4: float = Field(..., ge=0, le=2000000)
    PAY_AMT5: float = Field(..., ge=0, le=2000000)
    PAY_AMT6: float = Field(..., ge=0, le=2000000)

    @model_validator(mode="after")
    def ensure_finite(self):
        for key, value in self.model_dump().items():
            if isinstance(value, (int, float)) and not math.isfinite(value):
                raise ValueError(f"{key}: giá trị phải hữu hạn")
        return self

    model_config = ConfigDict(extra="forbid", json_schema_extra= {
            "example": {
                "LIMIT_BAL": 120000, "SEX": 2, "EDUCATION": 2, "MARRIAGE": 2, "AGE": 26,
                "PAY_1": -1, "PAY_2": 2, "PAY_3": 0, "PAY_4": 0, "PAY_5": 0, "PAY_6": 2,
                "BILL_AMT1": 2682, "BILL_AMT2": 3272, "BILL_AMT3": 3455, "BILL_AMT4": 3261,
                "BILL_AMT5": 0, "BILL_AMT6": 0,
                "PAY_AMT1": 0, "PAY_AMT2": 1000, "PAY_AMT3": 1000, "PAY_AMT4": 1000,
                "PAY_AMT5": 0, "PAY_AMT6": 2000,
            }
        })


class ExternalLoan(BaseModel):
    """User-declared borrowing from another lender; not a UCI model feature.

    Amounts are expressed in `currency`, converted to NT$ for summary only.
    One loan per record; no personal bank-account identifiers are collected.
    """
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    lender_type: str = Field(..., pattern="^(BANK|FINANCE_COMPANY|OTHER_LENDER)$")
    lender_name: str | None = Field(None, max_length=100)
    currency: str = Field("VND", pattern="^(VND|USD|NTD|EUR)$")
    initial_principal: float | None = Field(None, ge=0, le=1e12)
    outstanding_principal: float = Field(..., ge=0, le=1e12)
    annual_interest_pct: float | None = Field(None, ge=0, le=300)
    original_term_months: int | None = Field(None, ge=1, le=600)
    months_elapsed: int | None = Field(None, ge=0, le=600)
    monthly_payment: float | None = Field(None, ge=0, le=1e12)
    days_past_due: int | None = Field(None, ge=0, le=3650)
    missed_payments_6m: int | None = Field(None, ge=0, le=6)
    payment_status: str = Field("UNKNOWN", pattern="^(ON_TIME|LATE|UNKNOWN)$")
    evidence_status: str = Field("SELF_REPORTED", pattern="^SELF_REPORTED$")

    @model_validator(mode="after")
    def check_values(self):
        for key in ("initial_principal", "outstanding_principal", "annual_interest_pct", "monthly_payment"):
            val = getattr(self, key)
            if val is not None and not math.isfinite(val):
                raise ValueError(f"{key}: not finite")
        # A genuinely overdue loan can be older than its original term.
        if self.days_past_due is not None:
            if self.payment_status == "ON_TIME" and self.days_past_due > 0:
                raise ValueError("ON_TIME is inconsistent with days_past_due > 0")
            if self.payment_status == "LATE" and self.days_past_due == 0:
                raise ValueError("LATE is inconsistent with days_past_due == 0")
        return self


class ApplicantContext(BaseModel):
    """Unverified user-declared context; NOT used by existing UCI credit risk model."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    employment_status: str | None = Field(None, max_length=60)
    occupation: str | None = Field(None, max_length=100)
    monthly_income: float | None = Field(None, ge=0, le=1e12)
    # Six chronological observations: month 1 is the most recent, month 6 is oldest.
    income_history_6m: list[float | None] | None = Field(None, min_length=6, max_length=6)
    monthly_revenue: float | None = Field(None, ge=0, le=1e12)
    monthly_debt_payment: float | None = Field(None, ge=0, le=1e12)
    employment_months: int | None = Field(None, ge=0, le=1000)
    num_active_loans: int | None = Field(None, ge=0, le=100)
    recent_credit_score: int | None = Field(None, ge=0, le=1000)
    credit_score_date: str | None = Field(None, max_length=10)
    income_currency: str = Field("VND", pattern="^(VND|USD|NTD|EUR)$")
    hometown: str | None = Field(None, max_length=100)
    birth_year: int | None = Field(None, ge=1900, le=2100)
    external_loans: list[ExternalLoan] = Field(default_factory=list, max_length=20)
    # --- V12: nhà ở và hộ gia đình (tự khai, CHƯA xác minh, CHƯA dùng để tính PD) ---
    housing_status: str | None = Field(None, pattern="^(OWNED|MORTGAGE|RENT|FAMILY|OTHER)$")
    monthly_rent: float | None = Field(None, ge=0, le=1e12)               # chỉ khi RENT
    monthly_mortgage_payment: float | None = Field(None, ge=0, le=1e12)   # chỉ khi MORTGAGE
    has_family: bool | None = None                                         # đang sống/chi tiêu chung với gia đình
    household_size: int | None = Field(None, ge=1, le=30)                  # gồm cả bản thân
    num_dependents: int | None = Field(None, ge=0, le=29)                  # người phụ thuộc về tài chính
    household_income_monthly: float | None = Field(None, ge=0, le=1e12)    # tổng thu nhập cả hộ, gồm bản thân
    spouse_income_monthly: float | None = Field(None, ge=0, le=1e12)
    other_income_monthly: float | None = Field(None, ge=0, le=1e12)        # thu nhập khác của cá nhân (cho thuê, trợ cấp...)
    # --- V12b: tài sản và lịch sử xin vay (theo các cột của bộ Home Credit) ---
    owns_car: bool | None = None
    car_age_years: float | None = Field(None, ge=0, le=60)                 # chỉ khi owns_car = true
    credit_enquiries_12m: int | None = Field(None, ge=0, le=200)           # số lần tổ chức tín dụng tra cứu hồ sơ trong 12 tháng
    prior_loan_refusals: int | None = Field(None, ge=0, le=100)            # số lần từng bị từ chối vay
    # --- V12c: phần mở rộng "khả năng chi trả" (tự khai, không đổi PD) ---
    car_financing: str | None = Field(None, pattern="^(OWNED_OUTRIGHT|INSTALLMENT)$")  # đã trả đủ / còn góp
    monthly_car_payment: float | None = Field(None, ge=0, le=1e12)        # chỉ khi INSTALLMENT
    monthly_card_payment: float | None = Field(None, ge=0, le=1e12)       # trả nợ thẻ/tín dụng mỗi tháng
    household_living_expense_monthly: float | None = Field(None, ge=0, le=1e12)  # chi phí gia đình/con cái mỗi tháng
    last_loan_date: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")      # ngày vay gần nhất (YYYY-MM-DD)

    @model_validator(mode="after")
    def valid_history(self):
        if self.income_history_6m is not None:
            for income in self.income_history_6m:
                if income is not None and (not math.isfinite(income) or not 0 <= income <= 1e12):
                    raise ValueError("income_history_6m: invalid income")
        return self

    @model_validator(mode="after")
    def valid_housing_household(self):
        # Tiền thuê/trả góp nhà chỉ có nghĩa với đúng loại nhà ở; sai loại thì báo lỗi rõ thay vì lẳng lặng bỏ qua.
        if self.monthly_rent is not None and self.housing_status not in (None, "RENT"):
            raise ValueError("monthly_rent chỉ dùng khi housing_status = RENT")
        if self.monthly_mortgage_payment is not None and self.housing_status not in (None, "MORTGAGE"):
            raise ValueError("monthly_mortgage_payment chỉ dùng khi housing_status = MORTGAGE")
        if self.household_size is not None and self.num_dependents is not None and self.num_dependents >= self.household_size:
            raise ValueError("num_dependents phải nhỏ hơn household_size (household_size đã gồm bản thân)")
        if self.car_financing is not None and self.owns_car is not True:
            raise ValueError("car_financing chỉ dùng khi owns_car = true")
        if self.monthly_car_payment is not None and self.car_financing != "INSTALLMENT":
            raise ValueError("monthly_car_payment chỉ dùng khi car_financing = INSTALLMENT")
        if self.last_loan_date is not None:
            from datetime import date
            try:
                d = date.fromisoformat(self.last_loan_date)
            except ValueError:
                raise ValueError("last_loan_date không phải ngày hợp lệ")
            if d > date.today():
                raise ValueError("last_loan_date không được ở tương lai")
        if self.car_age_years is not None and self.owns_car is False:
            raise ValueError("car_age_years chỉ dùng khi owns_car = true")
        return self



class PredictRequest(BaseModel):
    """
    Request gửi lên /api/v1/predict. `financial` cố định 23 trường (gắn chặt với
    model ML đã huấn luyện). `identity` CỐ TÌNH để dạng dict tự do (không liệt kê
    cứng từng trường) — khớp đúng tinh thần "thêm cột trong bảng customers thì
    frontend/backend tự nhận thêm, không cần sửa Pydantic model ở đây". Backend
    tự lọc lại đúng cột hợp lệ trong src/persistence/customers.py.
    """
    model_config = ConfigDict(extra="forbid")
    identity: dict[str, str | None] | None = None

    @model_validator(mode="after")
    def restrict_identity(self):
        if self.identity is not None:
            allowed = {"full_name", "phone", "email", "address"}
            if set(self.identity) - allowed:
                raise ValueError("Định danh không hợp lệ; CCCD không thu thập ở bản demo")
            for key, value in self.identity.items():
                if value is not None and (not isinstance(value, str) or len(value) > 255):
                    raise ValueError(f"{key}: dữ liệu định danh không hợp lệ")
        return self
    financial: CustomerInput
    applicant_context: ApplicantContext | None = None