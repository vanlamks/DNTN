"""Pydantic schema cho kết quả dự báo trả về frontend."""
from pydantic import BaseModel


class RiskLevel(BaseModel):
    level: int
    label: str


class PredictionResult(BaseModel):
    probability_default: float                   # PD đã điều chỉnh mặt bằng (V19)
    probability_default_uci: float | None = None  # PD gốc của model UCI, để đối chiếu
    credit_score: float
    segment: int
    risk_level: RiskLevel
    algorithm: str
    model_strategy: str
    prediction_id: int | None = None  # id dòng trong bảng predictions (nếu đã lưu)
    saved: bool = False
    claim_token: str | None = None               # True nếu đã lưu thành công vào PostgreSQL
    ensemble: dict | None = None                 # V20: PD1 / PD2 / PD cuối (gộp model 1 + model 2)
    segment_name: str | None = None              # V30: tên phân khúc (chỉ hiển thị cho vai trò phân tích)
    segment_default_rate: float | None = None    # tỷ lệ vỡ nợ lịch sử (UCI) của phân khúc
    segment_share: float | None = None           # tỷ trọng phân khúc trong dữ liệu huấn luyện
    affordability: dict | None = None            # V12: chỉ số gánh nặng chi trả từ thông tin tự khai; KHÔNG ảnh hưởng PD


class ShapExplanation(BaseModel):
    base_value: float
    shap_values: dict[str, float]
    # --- Phần mở rộng (tuỳ chọn, chỉ có khi có models/v4/explain_reference.json) ---
    probability_default: float | None = None   # PD đã hiệu chỉnh của khách này
    risk_level: RiskLevel | None = None
    pd_percentile: float | None = None         # % khách trong dữ liệu tham chiếu có PD thấp hơn/bằng
    reference: dict | None = None              # default_rate, n_rows của dữ liệu tham chiếu
    groups: list[dict] = []                    # SHAP gộp theo nhóm yếu tố + độ nhấn (emphasis)
    features: list[dict] = []                  # từng đặc trưng: giá trị, phân vị, mức ảnh hưởng so với điển hình
    what_if: dict | None = None                # counterfactual: đổi đầu vào nào thì PD đổi bao nhiêu
    notes: list[str] = []
