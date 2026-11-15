"""
Các bảng PostgreSQL.

Kết quả pipeline (mỗi lần chạy `python main.py --save-db` tạo 1 dòng pipeline_runs):
    pipeline_runs -> model_metrics, bootstrap_results, segment_profiles
Dự đoán từ web demo:
    predictions
"""
from datetime import datetime

from sqlalchemy import (
    JSON, BigInteger, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# JSONB trên PostgreSQL (truy vấn được vào bên trong), JSON thường trên DB khác.
JsonType = JSON().with_variant(JSONB(), "postgresql")
BigIntPk = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    pass


class PipelineRun(Base):
    """
    Mục 11 (Prediction Traceability) — mỗi lần chạy `python main.py --save-db`
    tạo 1 dòng ở đây, Prediction.pipeline_run_id trỏ ngược lại dòng này để biết
    đúng dataset/code nào đã tạo ra model đang phục vụ dự đoán.
    """
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    seed: Mapped[int] = mapped_column(Integer, index=True)
    n_pca_components: Mapped[int] = mapped_column(Integer)
    n_clusters: Mapped[int] = mapped_column(Integer)
    algorithms: Mapped[list] = mapped_column(JsonType)
    dataset_hash: Mapped[str | None] = mapped_column(String(64))  # SHA-256 của data/raw/dt.xlsx
    code_version: Mapped[str | None] = mapped_column(String(40))  # git commit hash, None nếu không phải git repo
    status: Mapped[str] = mapped_column(String(20), default="completed", server_default="completed")
    feature_version: Mapped[str | None] = mapped_column(String(80))
    config: Mapped[dict | None] = mapped_column(JsonType)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    algorithm: Mapped[str] = mapped_column(String(50))
    strategy: Mapped[str] = mapped_column(String(50))  # Model1_Baseline | Model2_BaselineSegment | Model3_Segmented
    auc_roc: Mapped[float] = mapped_column(Float)
    pr_auc: Mapped[float] = mapped_column(Float)
    precision: Mapped[float] = mapped_column(Float)
    recall: Mapped[float] = mapped_column(Float)
    f1: Mapped[float] = mapped_column(Float)
    ks_statistic: Mapped[float] = mapped_column(Float)


class BootstrapResult(Base):
    __tablename__ = "bootstrap_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    algorithm: Mapped[str] = mapped_column(String(50))
    mean_diff: Mapped[float] = mapped_column(Float)  # ΔAUC = Segmented - Baseline
    ci_lower: Mapped[float] = mapped_column(Float)
    ci_upper: Mapped[float] = mapped_column(Float)
    significant: Mapped[bool] = mapped_column(Boolean)


class SegmentProfile(Base):
    __tablename__ = "segment_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    segment: Mapped[int] = mapped_column(Integer)
    n_customers: Mapped[int] = mapped_column(Integer)
    default_rate: Mapped[float] = mapped_column(Float)
    avg_limit_bal: Mapped[float] = mapped_column(Float)
    avg_age: Mapped[float] = mapped_column(Float)
    avg_pay_1: Mapped[float] = mapped_column(Float)
    avg_bill_amt1: Mapped[float] = mapped_column(Float)
    avg_pay_amt1: Mapped[float] = mapped_column(Float)
    label: Mapped[str | None] = mapped_column(String(150))
    risk_rank: Mapped[int | None] = mapped_column(Integer)


class User(Base):
    """
    Tài khoản đăng nhập. KHÔNG BAO GIỜ lưu mật khẩu gốc — chỉ lưu
    `password_hash` (bcrypt).

    LUỒNG (đã đổi theo thiết kế mới):
    - Tự đăng ký qua /auth/register -> status="ACTIVE" NGAY, tự gán role USER
      — không cần Admin duyệt (đúng luồng "dự đoán xong -> mời tạo tài khoản").
    - Muốn lên STAFF/ANALYST: CHỈ Admin mới gán được (role không tự xin được),
      qua POST /users/{id}/roles/{role_code} — status không đổi, chỉ thêm role.
    - status="PENDING"/"REJECTED"/"DISABLED" vẫn giữ lại cho các luồng quản trị
      khác sau này (vd. Admin tự tạo tài khoản rồi yêu cầu duyệt thủ công).
    """
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','ACTIVE','REJECTED','DISABLED')", name="ck_users_status_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(120), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", server_default="ACTIVE")
    # PENDING | ACTIVE | REJECTED | DISABLED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Role(Base):
    """Nhóm quyền — CHỈ là nhãn gom nhóm, bản thân Role không quyết định được
    làm gì; quyền thật nằm ở bảng permissions qua role_permissions."""
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)  # ADMIN, ANALYST, STAFF, USER
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(String(255))


class Permission(Base):
    """
    Quyền hạt mịn, dạng resource + action (vd. CUSTOMER_READ, CUSTOMER_PII_READ,
    PREDICTION_CREATE...). KHÔNG hard-code "ADMIN = được tất cả" — mọi quyền
    đều phải liệt kê tường minh trong role_permissions.
    """
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)  # vd. CUSTOMER_PII_READ
    resource: Mapped[str] = mapped_column(String(50))  # vd. customer
    action: Mapped[str] = mapped_column(String(50))    # vd. pii_read
    description: Mapped[str | None] = mapped_column(String(255))


class UserRole(Base):
    """Quan hệ N:M giữa users và roles — 1 user có thể có nhiều role."""
    __tablename__ = "user_roles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)


class RolePermission(Base):
    """Quan hệ N:M giữa roles và permissions."""
    __tablename__ = "role_permissions"

    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True)


class PasswordResetRequest(Base):
    """Yêu cầu đặt lại mật khẩu cần ADMIN xử lý (khách không có email, hoặc gửi mail không được).
    contact_phone là bản chụp SĐT trong hồ sơ lúc yêu cầu, để ADMIN gọi lại xác minh trước khi đặt lại."""
    __tablename__ = "password_reset_requests"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','DONE','DISMISSED')", name="ck_pwreset_status_valid"),
        Index("ix_pwreset_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    contact_phone: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(12), default="PENDING", server_default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    handled_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Base):
    """
    Nhật ký truy vết — KHÁC với `predictions` (predictions trả lời "hệ thống
    đã dự đoán gì", audit_logs trả lời "ai đã làm gì với hệ thống/dữ liệu").
    APPEND-ONLY theo thiết kế: không có API update/delete cho bảng này ở tầng
    service — chỉ ghi thêm (xem src/persistence/audit.py).
    """
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_resource", "resource", "resource_id"),
        Index("ix_audit_logs_request_id", "request_id"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(50))     # vd. VIEW_CUSTOMER, DELETE_CUSTOMER, LOGIN
    resource: Mapped[str] = mapped_column(String(50))   # vd. customers, predictions, users
    resource_id: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    # Mục 9 (request tracing): truy ngược 1 request cụ thể đã gọi endpoint nào.
    request_id: Mapped[str | None] = mapped_column(String(36))  # uuid4, sinh ở middleware backend/main.py
    endpoint: Mapped[str | None] = mapped_column(String(255))
    http_method: Mapped[str | None] = mapped_column(String(10))
    extra_data: Mapped[dict | None] = mapped_column(JsonType)  # ĐÃ qua sanitize_extra_data() — xem audit.py


class Customer(Base):
    """
    Hồ sơ khách hàng để tra cứu lại khi vay tiếp — không bắt buộc điền đủ cả 3
    định danh (CCCD/SĐT/Email), chỉ cần ít nhất 1 cái để tìm lại được sau này.
    Mỗi định danh (nếu có giá trị) là duy nhất trong toàn hệ thống; NULL được
    phép trùng nhau (chuẩn SQL: UNIQUE không áp dụng cho NULL) nên nhiều khách
    hàng cùng "chưa điền SĐT" vẫn tạo được bình thường.

    QUAN TRỌNG — TỰ ĐỘNG HOÁ FRONTEND:
    Mỗi cột có `info={"label": {...}, "lookupable": bool}`. Backend đọc đúng
    metadata này để trả về qua API /api/v1/customers/schema, và frontend tự vẽ
    form theo đó — KHÔNG cần sửa code React. Muốn thêm trường mới (vd. nghề
    nghiệp), chỉ cần thêm 1 cột Mapped[...] có đủ "info" bên dưới, chạy
    `alembic revision --autogenerate` + `alembic upgrade head`, xong — form web
    tự hiện thêm ô nhập mới ở lần tải trang kế tiếp.
    """
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str | None] = mapped_column(String(150), info={
        "label": {"vi": "Họ và tên", "en": "Full Name", "zh": "姓名"}, "lookupable": False,
    })
    address: Mapped[str | None] = mapped_column(String(255), info={
        "label": {"vi": "Địa chỉ", "en": "Address", "zh": "地址"}, "lookupable": False,
    })
    phone: Mapped[str | None] = mapped_column(String(20), unique=True, info={
        "label": {"vi": "Số điện thoại", "en": "Phone Number", "zh": "电话号码"}, "lookupable": True,
    })
    email: Mapped[str | None] = mapped_column(String(120), unique=True, info={
        "label": {"vi": "Email", "en": "Email", "zh": "电子邮箱"}, "lookupable": True,
    })
    national_id: Mapped[str | None] = mapped_column(String(20), unique=True, info={
        "label": {"vi": "CCCD", "en": "National ID", "zh": "身份证号"}, "lookupable": True,
    })  # CCCD
    # Liên kết với tài khoản đăng nhập (nếu khách chọn "Tạo tài khoản để lưu và
    # tra cứu lịch sử" sau khi dự đoán). NULL = khách chưa từng tạo tài khoản,
    # vẫn là Customer hợp lệ (tra cứu được bằng CCCD/SĐT/Email như cũ).
    # unique=True: 1 tài khoản chỉ khớp với ĐÚNG 1 hồ sơ khách hàng.
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), unique=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Prediction(Base):
    """
    Mục 11 (Traceability): pipeline_run_id + model_version trả lời "dự đoán
    này do model nào, huấn luyện từ seed/dataset nào tạo ra".
    Mục 12 (DB CHECK constraints): probability_default trong [0,1], risk_level
    trong {1..5} — chặn ở TẦNG DATABASE, không chỉ Pydantic/React.

    customer_id vs created_by vs (Customer.user_id — xem class Customer):
    - customer_id: dự đoán này THUỘC VỀ hồ sơ khách hàng nào (luôn có nếu khách
      điền >=1 định danh, kể cả khách CHƯA từng tạo tài khoản).
    - created_by: AI (tài khoản đăng nhập) là người BẤM NÚT tạo dự đoán này —
      dùng khi STAFF/ANALYST xử lý hồ sơ hộ khách, KHÁC với customer_id.
    - Khách tự dự đoán qua form công khai: customer_id có thể có (nếu điền
      định danh), created_by luôn NULL (chưa đăng nhập lúc đó).
    """
    __tablename__ = "predictions"
    __table_args__ = (
        Index("ix_predictions_created_at", "created_at"),
        Index("ix_predictions_risk_level", "risk_level"),
        CheckConstraint("probability_default >= 0 AND probability_default <= 1",
                         name="ck_predictions_probability_range"),
        CheckConstraint("risk_level >= 1 AND risk_level <= 5", name="ck_predictions_risk_level_range"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), index=True
    )  # NULL nếu khách hàng không điền định danh nào (dự đoán ẩn danh)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )  # NULL nếu dự đoán từ /api/v1/predict công khai (khách vãng lai, không đăng nhập)
    # Dự đoán công khai (created_by NULL) được "nhận" bởi tài khoản vừa tạo từ claim_token
    # của CHÍNH dự đoán đó. Quyền xem lịch sử gắn với dự đoán đã thực hiện (created_by hoặc
    # claimed_by), KHÔNG gắn với SĐT/email gõ vào — vì định danh chưa được xác thực (OTP),
    # nếu gắn theo định danh thì ai gõ SĐT của người khác cũng đọc được lịch sử họ.
    claimed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    pipeline_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="SET NULL"), index=True
    )  # NULL nếu model đang phục vụ chưa từng được huấn luyện kèm --save-db
    model_version: Mapped[str | None] = mapped_column(String(100))
    feature_version: Mapped[str | None] = mapped_column(String(80))
    pd_raw: Mapped[float | None] = mapped_column(Float)
    pd_calibrated: Mapped[float | None] = mapped_column(Float)
    risk_scale_version: Mapped[str | None] = mapped_column(String(50))
    all_model_results: Mapped[dict | None] = mapped_column(JsonType)  # vd. "xgboost:segmented:seed42"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    input_data: Mapped[dict] = mapped_column(JsonType)  # 23 trường khách hàng gốc
    applicant_context: Mapped[dict | None] = mapped_column(JsonType)  # optional, excluded from legacy model
    ensemble: Mapped[dict | None] = mapped_column(JsonType)  # V20: PD1 / PD2 / PD cuối và lý do
    probability_default: Mapped[float] = mapped_column(Float)
    credit_score: Mapped[float] = mapped_column(Float)
    segment: Mapped[int] = mapped_column(Integer)
    risk_level: Mapped[int] = mapped_column(Integer)
    risk_label: Mapped[str] = mapped_column(String(30))
    algorithm: Mapped[str] = mapped_column(String(50))
    model_strategy: Mapped[str] = mapped_column(String(50))


class ModelArtifact(Base):
    __tablename__ = "model_artifacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    algorithm: Mapped[str] = mapped_column(String(50))
    strategy: Mapped[str] = mapped_column(String(50))
    file_path: Mapped[str] = mapped_column(String(512))
    sha256: Mapped[str] = mapped_column(String(64))
    feature_version: Mapped[str] = mapped_column(String(80))
    library_versions: Mapped[dict | None] = mapped_column(JsonType)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class ModelCalibration(Base):
    __tablename__ = "model_calibration"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    algorithm: Mapped[str] = mapped_column(String(50))
    strategy: Mapped[str] = mapped_column(String(50))
    bin_low: Mapped[float] = mapped_column(Float)
    bin_high: Mapped[float] = mapped_column(Float)
    n: Mapped[int] = mapped_column(Integer)
    mean_pd: Mapped[float | None] = mapped_column(Float)
    observed_rate: Mapped[float | None] = mapped_column(Float)

class ScoreDistribution(Base):
    __tablename__ = "score_distribution"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    algorithm: Mapped[str] = mapped_column(String(50))
    level: Mapped[int] = mapped_column(Integer)
    n: Mapped[int] = mapped_column(Integer)
    pct: Mapped[float] = mapped_column(Float)
    observed_default_rate: Mapped[float | None] = mapped_column(Float)

class GroupMetric(Base):
    __tablename__ = "group_metrics"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("pipeline_runs.id", ondelete="CASCADE"), index=True)
    algorithm: Mapped[str] = mapped_column(String(50))
    group_name: Mapped[str] = mapped_column(String(80))
    group_value: Mapped[str] = mapped_column(String(80))
    n: Mapped[int] = mapped_column(Integer)
    observed_rate: Mapped[float | None] = mapped_column(Float)
    mean_pd: Mapped[float | None] = mapped_column(Float)
    auc: Mapped[float | None] = mapped_column(Float)
    pct_level_4_5: Mapped[float | None] = mapped_column(Float)


class SegmentationReport(Base):
    """Báo cáo so sánh phân cụm PCA / không PCA (scripts/build_segmentation_report.py --save-db)."""
    __tablename__ = "segmentation_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    seed: Mapped[int] = mapped_column(Integer, index=True)
    n_train: Mapped[int] = mapped_column(Integer)
    n_features: Mapped[int] = mapped_column(Integer)
    n_components: Mapped[int] = mapped_column(Integer)
    chosen_space: Mapped[str] = mapped_column(String(10))   # 'pca' | 'raw'
    silhouette_pca: Mapped[float] = mapped_column(Float)
    silhouette_raw: Mapped[float] = mapped_column(Float)
    ari: Mapped[float] = mapped_column(Float)
    payload: Mapped[dict] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
