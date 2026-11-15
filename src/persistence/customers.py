"""
Tìm hoặc tạo/cập nhật khách hàng theo CCCD/SĐT/Email, và cung cấp metadata các
trường của bảng `customers` để frontend TỰ VẼ form — không cần sửa code React
khi thêm cột mới vào bảng. Xem docstring của class Customer trong schema.py.

Quy tắc tìm/cập nhật: chỉ cần khớp MỘT trong các định danh có lookupable=True
(hiện là CCCD, SĐT, Email) là coi như cùng một khách hàng. Nếu tìm thấy, các
trường được điền lần này sẽ GHI ĐÈ (cập nhật) dữ liệu cũ; trường nào bỏ trống
lần này thì giữ nguyên giá trị cũ, không xoá.
"""
import logging

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from src.persistence.db import session_scope
from src.persistence.schema import Customer, Prediction, User

logger = logging.getLogger(__name__)

# Các cột dữ liệu thật của khách hàng (loại trừ cột hệ thống/liên kết nội bộ —
# không phải thông tin người dùng tự điền qua form).
# QUAN TRỌNG: "user_id" PHẢI bị loại khỏi đây — nếu không, ai đó có thể gửi
# identity={"user_id": 999} qua API /predict để TỰ GÁN khách hàng cho tài
# khoản bất kỳ (chiếm đoạt liên kết). Việc gán user_id CHỈ được làm qua
# link_customer_to_user() bên dưới, gọi từ backend sau khi đã xác thực JWT.
_SYSTEM_COLUMNS = {"id", "created_at", "updated_at", "user_id"}


def _customer_columns():
    return [c for c in Customer.__table__.columns if c.name not in _SYSTEM_COLUMNS]


def get_customer_field_schema() -> list[dict]:
    """
    Trả về metadata từng trường của bảng customers, đọc trực tiếp từ
    Customer.__table__ (SQLAlchemy) — KHÔNG hard-code danh sách trường, nên
    thêm cột mới vào schema.py là API này tự trả thêm trường mới ngay, không
    cần sửa file này.
    """
    fields = []
    for col in _customer_columns():
        info = col.info or {}
        fields.append({
            "name": col.name,
            "label": info.get("label", {"vi": col.name, "en": col.name, "zh": col.name}),
            "lookupable": bool(info.get("lookupable", False)),
            "nullable": bool(col.nullable),
        })
    return fields


def _identity_field_names() -> set[str]:
    return {c.name for c in _customer_columns()}


def _lookupable_field_names() -> set[str]:
    return {c.name for c in _customer_columns() if (c.info or {}).get("lookupable")}


def _clean(value, field_name: str | None = None):
    """
    Chuẩn hoá chuỗi rỗng/khoảng trắng thành None để không tạo định danh giả.
    QUAN TRỌNG: còn chuẩn hoá theo từng loại trường để tránh tạo TRÙNG khách
    hàng chỉ vì khác định dạng nhập liệu (vd. "B@Gmail.com" vs "b@gmail.com",
    hoặc "091-234-5678" vs "0912345678" đều phải coi là CÙNG một khách hàng):
      - email       -> viết thường toàn bộ
      - phone       -> chỉ giữ lại chữ số (bỏ dấu cách, dấu gạch ngang, ngoặc...)
      - national_id -> chỉ giữ lại chữ số
    """
    if value is None:
        return None
    value = str(value).strip()
    if not value:
        return None
    if field_name == "email":
        value = value.lower()
    elif field_name in ("phone", "national_id"):
        value = "".join(ch for ch in value if ch.isdigit())
        if field_name == "phone" and value.startswith("84") and len(value) == 11:
            value = "0" + value[2:]
        if not value:
            return None
    return value


def find_or_create_customer_ex(identity: dict, overwrite: bool = False,
                               owner_user_id: int | None = None) -> tuple[int | None, bool]:
    """
    Trả về (customer_id, created). created=True nếu hồ sơ được TẠO MỚI ở lần gọi này.
    customer_id=None nếu không có định danh tra-cứu-được nào (dự đoán ẩn danh).

    overwrite=False (MẶC ĐỊNH, luồng công khai chưa đăng nhập): với hồ sơ ĐÃ CÓ chỉ điền
    vào chỗ còn TRỐNG, không bao giờ ghi đè giá trị cũ — nếu không, ai biết SĐT của người
    khác cũng sửa được tên/địa chỉ của họ. overwrite=True chỉ dành cho nhân viên có quyền
    CUSTOMER_UPDATE (xem routes/prediction*.py).
    `identity` có thể chứa cả khoá không thuộc bảng customers (bị bỏ qua an toàn).
    """
    valid_fields = _identity_field_names()
    lookup_fields = _lookupable_field_names()
    data = {f: _clean(identity.get(f), field_name=f) for f in valid_fields if f in identity}

    # Người đã đăng nhập (owner_user_id) và đã có hồ sơ của mình: dự đoán luôn thuộc hồ sơ ĐÓ,
    # chỉ điền vào chỗ trống, không tạo khách hàng khác.
    if owner_user_id is not None:
        own = get_customer_by_user_id(owner_user_id)
        if own is not None:
            fill_blank_fields(own["id"], data)
            return own["id"], False

    if not any(data.get(f) for f in lookup_fields):
        return None, False

    with session_scope() as s:
        conditions = [getattr(Customer, f) == data[f] for f in lookup_fields if data.get(f)]
        existing = s.scalars(select(Customer).where(or_(*conditions))).first()

        if existing and not overwrite:
            # Unverified identity must not establish ownership or update an existing profile.
            # Save the prediction without a customer link; a claim token still transfers ONLY
            # this prediction, never another person's customer history.
            return None, False

        if existing:
            for field, value in data.items():
                if value is None:
                    continue
                if not overwrite and getattr(existing, field) not in (None, ""):
                    continue  # công khai: giữ nguyên dữ liệu cũ
                if field in lookup_fields:
                    # giá trị định danh này đã thuộc về HỒ SƠ KHÁC -> không gán (tránh trùng UNIQUE)
                    taken = s.scalars(select(Customer.id).where(
                        getattr(Customer, field) == value, Customer.id != existing.id)).first()
                    if taken is not None:
                        continue
                setattr(existing, field, value)
            s.flush()
            logger.info("Dùng hồ sơ khách hàng có sẵn, customer_id=%s", existing.id)
            return existing.id, False

        try:
            new_customer = Customer(**data)
            if owner_user_id is not None:   # người dùng tự tạo hồ sơ cho chính mình -> gắn tài khoản
                new_customer.user_id = owner_user_id
            s.add(new_customer)
            s.flush()
            logger.info("Tạo khách hàng mới, customer_id=%s", new_customer.id)
            return new_customer.id, True
        except IntegrityError:
            # Hiếm gặp: 2 request gần như đồng thời cùng tạo 1 khách hàng mới (race condition).
            s.rollback()
            logger.warning("Trùng định danh khi tạo mới (race condition) — tìm lại bản ghi đã có.")
            # Do not implicitly attach an unverified user to an existing profile.
            existing_retry = s.scalars(select(Customer).where(or_(*conditions))).first()
            return (existing_retry.id if existing_retry and overwrite else None), False


def find_or_create_customer(identity: dict, overwrite: bool = False) -> int | None:
    """Giữ lại cho nơi chỉ cần id. Xem find_or_create_customer_ex."""
    return find_or_create_customer_ex(identity, overwrite)[0]


def mask_pii(customer: dict) -> dict:
    """
    Che bớt CCCD/SĐT/Email — dùng cho CUSTOMER_READ (không có CUSTOMER_PII_READ).
    Theo đúng tài liệu RBAC mục 5: "xem Customer" không đồng nghĩa "xem toàn bộ
    Customer" — PII chỉ hiện đầy đủ khi có thêm quyền CUSTOMER_PII_READ.
    """
    masked = dict(customer)
    if masked.get("phone"):
        p = masked["phone"]
        masked["phone"] = ("*" * max(len(p) - 4, 0)) + p[-4:] if len(p) > 4 else "*" * len(p)
    if masked.get("email"):
        local, _, domain = masked["email"].partition("@")
        masked["email"] = (local[0] + "***@" + domain) if local and domain else "***"
    if masked.get("national_id"):
        n = masked["national_id"]
        masked["national_id"] = ("*" * max(len(n) - 3, 0)) + n[-3:] if len(n) > 3 else "*" * len(n)
    return masked


def list_customers(limit: int = 50) -> list[dict]:
    with session_scope() as s:
        rows = s.scalars(select(Customer).order_by(Customer.id.desc()).limit(limit)).all()
        return [{f: getattr(c, f) for f in _identity_field_names()} | {"id": c.id} for c in rows]


def get_customer(customer_id: int) -> dict | None:
    with session_scope() as s:
        c = s.get(Customer, customer_id)
        if c is None:
            return None
        return {f: getattr(c, f) for f in _identity_field_names()} | {"id": c.id}


def link_customer_to_user(customer_id: int, user_id: int) -> bool:
    """
    Gắn 1 hồ sơ khách hàng với 1 tài khoản đăng nhập — gọi SAU KHI tài khoản đã
    được tạo (từ backend, sau khi xác thực, KHÔNG BAO GIỜ nhận customer_id từ
    client không qua xác thực). Trả về False nếu customer không tồn tại hoặc
    đã bị gắn với tài khoản KHÁC rồi (user_id unique — 1 khách hàng chỉ gắn
    được với đúng 1 tài khoản, không ghi đè âm thầm).
    """
    with session_scope() as s:
        customer = s.get(Customer, customer_id)
        if customer is None:
            return False
        if customer.user_id is not None and customer.user_id != user_id:
            return False  # đã gắn với tài khoản khác — không ghi đè
        customer.user_id = user_id
        return True


def get_customer_by_user_id(user_id: int) -> dict | None:
    """Tìm hồ sơ khách hàng gắn với 1 tài khoản — dùng cho GET /my-predictions."""
    with session_scope() as s:
        customer = s.scalars(select(Customer).where(Customer.user_id == user_id)).first()
        if customer is None:
            return None
        return {f: getattr(customer, f) for f in _identity_field_names()} | {"id": customer.id}


def customer_exists(field: str, value: str) -> bool:
    """
    Kiểm tra TỒN TẠI (không trả PII) — dùng cho kiểm tra tức thời lúc người
    dùng đang gõ (vd. gõ xong SĐT 10 số thì tự hỏi server), AN TOÀN để public
    gọi vì chỉ trả true/false, không lộ tên/địa chỉ/khách hàng nào cụ thể.
    """
    lookup_fields = _lookupable_field_names()
    if field not in lookup_fields:
        raise ValueError(
            f"Trường tra cứu không hợp lệ: {field}. Các trường tra cứu được: {sorted(lookup_fields)}"
        )
    cleaned_value = _clean(value, field_name=field)
    if not cleaned_value:
        return False
    with session_scope() as s:
        existing = s.scalars(
            select(Customer.id).where(getattr(Customer, field) == cleaned_value)
        ).first()
        return existing is not None


def find_customer(field: str, value: str) -> dict | None:
    """
    Tra cứu 1 khách hàng theo đúng 1 định danh tra-cứu-được (field phải nằm
    trong danh sách lookupable=True), kèm dữ liệu tài chính (23 trường) của lần
    dự đoán GẦN NHẤT của khách đó, để frontend điền sẵn lại vào form.
    """
    lookup_fields = _lookupable_field_names()
    if field not in lookup_fields:
        raise ValueError(
            f"Trường tra cứu không hợp lệ: {field}. Các trường tra cứu được: {sorted(lookup_fields)}"
        )
    cleaned_value = _clean(value, field_name=field)
    if not cleaned_value:
        return None

    with session_scope() as s:
        customer = s.scalars(
            select(Customer).where(getattr(Customer, field) == cleaned_value)
        ).first()
        if not customer:
            return None

        last_prediction = s.scalars(
            select(Prediction)
            .where(Prediction.customer_id == customer.id)
            .order_by(Prediction.id.desc())
            .limit(1)
        ).first()

        result = {f: getattr(customer, f) for f in _identity_field_names()}
        result["id"] = customer.id
        result["last_financial_data"] = last_prediction.input_data if last_prediction else None
        result["last_prediction_at"] = (
            last_prediction.created_at.isoformat() if last_prediction else None
        )
        return result


def fill_blank_fields(customer_id: int, data: dict, editable: tuple = ()) -> tuple[list[str], list[dict]]:
    """
    Chỉ ĐIỀN VÀO Ô TRỐNG của hồ sơ `customer_id`; không ghi đè giá trị đã có, không tạo khách hàng khác.
    Trả về (các trường đã điền, các trường bị bỏ qua kèm lý do). Một định danh (SĐT/Email/CCCD) đã thuộc hồ sơ
    khác thì bị bỏ qua (không gộp, không chiếm hồ sơ của người khác). Email mới cũng được ghi vào tài khoản
    đăng nhập nếu tài khoản chưa có email (để đăng nhập được bằng email đó).
    """
    lookup_fields = _lookupable_field_names()
    valid = _identity_field_names()
    filled, skipped = [], []
    with session_scope() as s:
        c = s.get(Customer, customer_id)
        if c is None:
            return filled, [{"field": "*", "reason": "không tìm thấy hồ sơ"}]
        for field, raw in data.items():
            if field not in valid:
                continue
            value = _clean(raw, field_name=field)
            if value is None:
                continue
            current = getattr(c, field)
            if current not in (None, ""):
                if field in editable:            # trường không phải định danh (họ tên, địa chỉ): chủ hồ sơ được sửa
                    if current != value:
                        setattr(c, field, value); filled.append(field)
                    continue
                if current != value:
                    skipped.append({"field": field, "reason": "đã có giá trị, không ghi đè (liên hệ nhân viên để sửa)"})
                continue
            if field in lookup_fields:
                taken = s.scalars(select(Customer.id).where(getattr(Customer, field) == value, Customer.id != c.id)).first()
                if taken is not None:
                    skipped.append({"field": field, "reason": "giá trị này đã thuộc hồ sơ khác"})
                    continue
            setattr(c, field, value)
            filled.append(field)
            if field == "email" and c.user_id is not None:
                u = s.get(User, c.user_id)
                if u is not None and not u.email:
                    clash = s.scalars(select(User.id).where(User.email == value, User.id != u.id)).first()
                    if clash is None:
                        u.email = value
        s.flush()
    return filled, skipped


def update_own_profile(user_id: int, data: dict) -> dict:
    """PUT /customers/me: người đăng nhập bổ sung SĐT/Email/tên... vào CHÍNH hồ sơ của mình (chỉ ô trống)."""
    own = get_customer_by_user_id(user_id)
    if own is None:
        cleaned = {k: _clean(v, field_name=k) for k, v in data.items() if k in _identity_field_names()}
        if not any(cleaned.get(f) for f in _lookupable_field_names()):
            raise ValueError("Cần ít nhất một SĐT, Email hoặc CCCD để tạo hồ sơ")
        cid, created = find_or_create_customer_ex(cleaned, overwrite=False, owner_user_id=user_id)
        if cid is None:
            raise ValueError("Định danh này đã thuộc hồ sơ khác, không thể gắn vào tài khoản của bạn")
        return {"customer": get_customer(cid), "filled": [k for k, v in cleaned.items() if v], "skipped": [], "created": True}
    filled, skipped = fill_blank_fields(own["id"], data, editable=("full_name", "address"))
    return {"customer": get_customer(own["id"]), "filled": filled, "skipped": skipped, "created": False}
