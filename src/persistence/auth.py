"""
Băm mật khẩu (bcrypt) và JWT (đăng nhập/xác thực).

CHÚ Ý QUAN TRỌNG: cố tình dùng thư viện `bcrypt` trực tiếp, KHÔNG qua
`passlib`, vì passlib 1.7.x hiện không tương thích với bcrypt>=4.1 (lỗi
`AttributeError: module 'bcrypt' has no attribute '__about__'` — lỗi đã biết
trong cộng đồng, không phải do code ở đây sai). Nếu sau này muốn đổi sang
argon2 hay thư viện khác, chỉ cần sửa 2 hàm hash_password/verify_password.
"""
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

_INSECURE_PLACEHOLDERS = {"", "CHANGE_ME_INSECURE_DEFAULT_SECRET"}
_env_secret = os.getenv("JWT_SECRET", "").strip()
if _env_secret in _INSECURE_PLACEHOLDERS:
    # FAIL-SAFE: thiếu JWT_SECRET (hoặc còn giữ giá trị mẫu công khai trong source)
    # thì KHÔNG dùng khoá đoán được — ai biết khoá mặc định đều tự ký được token
    # ADMIN. Sinh khoá ngẫu nhiên cho mỗi lần khởi động: an toàn, đổi lại mọi
    # token cũ mất hiệu lực khi restart (phải đăng nhập lại). Đặt JWT_SECRET trong
    # .env để token sống qua các lần restart.
    JWT_SECRET = secrets.token_hex(32)
    logging.getLogger(__name__).warning(
        "JWT_SECRET chưa được cấu hình trong .env — dùng khoá NGẪU NHIÊN tạm thời "
        "(token mất hiệu lực khi khởi động lại). Tạo khoá cố định bằng: "
        'python -c "import secrets; print(secrets.token_hex(32))"'
    )
else:
    JWT_SECRET = _env_secret
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))  # mặc định 8 tiếng


def hash_password(plain_password: str) -> str:
    """Băm mật khẩu bằng bcrypt. KHÔNG BAO GIỜ lưu plain_password vào DB."""
    import bcrypt  # dependency must be installed to support V3 bcrypt hashes
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        import bcrypt
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        # password_hash lưu trong DB bị hỏng/sai định dạng — coi như sai mật khẩu,
        # không để lộ lỗi hệ thống ra ngoài qua exception.
        return False


def create_access_token(user_id: int, username: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    """
    Trả về payload nếu access token hợp lệ và chưa hết hạn, None nếu không.
    Từ chối claim token (type="claim") — claim token chỉ dùng để liên kết hồ
    sơ khi đăng ký, không được phép dùng thay access token để gọi API.
    """
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:  # gồm cả ExpiredSignatureError
        return None
    if payload.get("type") == "claim" or "sub" not in payload:
        return None
    return payload


# ---------------------------------------------------------------------------
# CLAIM TOKEN — chứng minh "tôi là người vừa tạo dự đoán này" để liên kết hồ
# sơ khách hàng vào tài khoản mới. Khác hẳn access token đăng nhập: loại
# "claim", chỉ chứa customer_id, sống ngắn, KHÔNG dùng để gọi API khác được
# (decode_access_token từ chối vì thiếu "sub"/sai "type" — xem bên dưới).
# ---------------------------------------------------------------------------
CLAIM_TOKEN_EXPIRE_MINUTES = int(os.getenv("CLAIM_TOKEN_EXPIRE_MINUTES", "30"))


def create_claim_token(prediction_id: int, customer_id: int | None, fresh: bool) -> str:
    """
    Gắn với ĐÚNG 1 dự đoán (prediction_id) vừa tạo trong phiên này — chỉ người nhận
    được response của dự đoán đó mới có token. fresh=True nghĩa là hồ sơ khách hàng được
    TẠO MỚI bởi chính request này (không phải khớp với hồ sơ có sẵn của người khác).
    """
    now = datetime.now(timezone.utc)
    payload = {
        "type": "claim",
        "prediction_id": prediction_id,
        "customer_id": customer_id,
        "fresh": fresh,
        "iat": now,
        "exp": now + timedelta(minutes=CLAIM_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_claim_token(token: str) -> dict | None:
    """Trả về {"prediction_id", "customer_id", "fresh"} nếu hợp lệ (đúng loại, chưa hết hạn)."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:  # gồm cả ExpiredSignatureError
        return None
    if payload.get("type") != "claim" or payload.get("prediction_id") is None:
        return None
    return {
        "prediction_id": int(payload["prediction_id"]),
        "customer_id": int(payload["customer_id"]) if payload.get("customer_id") is not None else None,
        "fresh": bool(payload.get("fresh", False)),
    }


# ---------------------------------------------------------------------------
# Token đặt lại mật khẩu (không cần bảng mới).
# Gắn với "dấu vân tay" của mật khẩu hiện tại: sau khi đổi mật khẩu thì token cũ tự vô hiệu → dùng được đúng 1 lần.
# ---------------------------------------------------------------------------
RESET_TOKEN_EXPIRE_MINUTES = int(os.getenv("RESET_TOKEN_EXPIRE_MINUTES", "15"))


def _pw_fingerprint(password_hash: str) -> str:
    import hashlib
    return hashlib.sha256((JWT_SECRET + password_hash).encode("utf-8")).hexdigest()[:24]


def create_reset_token(user_id: int, password_hash: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {"type": "pwd_reset", "sub": str(user_id), "pf": _pw_fingerprint(password_hash),
               "iat": now, "exp": now + timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_reset_token(token: str) -> dict | None:
    """Trả {"user_id", "pf"} nếu token hợp lệ và chưa hết hạn; việc so dấu vân tay do nơi gọi làm."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        return None
    if payload.get("type") != "pwd_reset" or not payload.get("sub") or not payload.get("pf"):
        return None
    return {"user_id": int(payload["sub"]), "pf": payload["pf"]}


def reset_token_matches(token_pf: str, current_password_hash: str) -> bool:
    return secrets.compare_digest(token_pf, _pw_fingerprint(current_password_hash))
