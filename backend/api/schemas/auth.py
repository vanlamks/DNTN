from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """
    Tự đăng ký tài khoản (kích hoạt ngay, role USER). Thường gọi sau khi khách
    dự đoán xong và chọn "Tạo tài khoản để lưu và tra cứu lịch sử".

    claim_token: (tuỳ chọn) token server TRẢ VỀ trong kết quả dự đoán công khai, sống 30
    phút, gắn với ĐÚNG dự đoán đó. Có token hợp lệ thì dự đoán đó được gắn vào tài khoản
    mới và hiện trong GET /my-predictions.

    VÌ SAO token gắn với DỰ ĐOÁN chứ không gắn với SĐT/Email/hồ sơ khách hàng: định danh
    gõ vào form CHƯA được xác thực (chưa có OTP). Nếu gắn theo định danh, ai gõ SĐT của
    người khác rồi đăng ký cũng đọc được lịch sử vay của họ. Gắn theo dự đoán thì mỗi
    người chỉ nhận được đúng những dự đoán do chính mình thực hiện.
    """
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr | None = None
    password: str = Field(..., min_length=8, max_length=72)  # bcrypt giới hạn 72 byte
    claim_token: str | None = None


class RegisterResponse(BaseModel):
    id: int
    username: str
    status: str
    prediction_claimed: bool = False  # dự đoán vừa thực hiện đã được gắn vào tài khoản mới
    customer_linked: bool = False     # hồ sơ khách hàng (nếu do chính lần dự đoán đó tạo mới) đã gắn
    message: str = "Đăng ký thành công — bạn có thể đăng nhập ngay."


class LoginRequest(BaseModel):
    identifier: str  # username hoặc email
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    email: str | None
    status: str
    roles: list[str] = []
    permissions: list[str] = []


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ApproveUserRequest(BaseModel):
    role_code: str = "USER"  # role gán cho user khi duyệt


class ForgotPasswordRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=120, description="Email, tên tài khoản hoặc SĐT/Gmail của hồ sơ")


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=20, max_length=2000)
    new_password: str = Field(..., min_length=8, max_length=72)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=8, max_length=72)
