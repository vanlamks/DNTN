"""Schema cho kịch bản dự báo (what-if tự do)."""
from pydantic import BaseModel, ConfigDict, Field

from backend.api.schemas.customer import ApplicantContext, CustomerInput


class ScenarioSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field("Kịch bản", max_length=60)
    overrides: dict[str, float] = Field(default_factory=dict, description="Gán thẳng giá trị cho từng trường")
    adjust: dict[str, float] = Field(default_factory=dict, description="Cú sốc theo nhóm: limit_factor, bill_factor, pay_amt_factor, delay_shift")


class SweepSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variable: str = Field(..., max_length=30)
    values: list[float] = Field(..., min_length=2, max_length=25)


class ScenarioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base: CustomerInput
    # Thông tin bổ sung (mô hình 2) nếu khách đã nhập khi dự báo: để PD gốc của kịch bản = PD đã hiện ở trang kết quả.
    applicant_context: ApplicantContext | None = None
    scenarios: list[ScenarioSpec] = Field(default_factory=list, max_length=6)
    sweep: SweepSpec | None = None
