# Tình trạng tích hợp — đối chiếu V3 và ROADMAP

## Đã sửa ở bản tích hợp
- Tích hợp 12 module V3 vào cấu trúc project gốc, thêm ba module trước đó bị thiếu: `rbac.py`, `audit.py`, `rate_limit.py`.
- Kích hoạt router `auth` và `predictions_protected` trong FastAPI.
- Đóng `/results/*` và `/customers/lookup` sau permission; `/explain` chỉ dùng cho người có quyền xem mô hình.
- Không cho dự đoán công khai gắn/cập nhật hồ sơ đã tồn tại; `claim_prediction` dùng UPDATE có điều kiện nguyên tử.
- Giới hạn miền đầu vào và từ chối trường dư. Giảm tiết lộ lỗi DB và /health; cấu hình CORS chặt hơn.
- Bổ sung `scripts/seed_rbac.py`, bộ test và hướng dẫn vận hành.

## Chưa đạt các gate trong ROADMAP
- Chưa khẳng định dữ liệu đầu ra đã hiệu chỉnh: mô hình cũ có `class_weight=balanced`; phải huấn luyện lại và đánh giá đủ 5 seed.
- Chưa có migration xác thực an toàn cho toàn bộ schema của V3 và các bảng quản trị mới; xem `docs/MIGRATION_PLAN.md`.
- Chưa có blind index + mã hoá dữ liệu định danh ở DB; tuyệt đối không triển khai công khai với dữ liệu cá nhân thực.
- Đã thêm trang đăng nhập/đăng ký và lịch sử cơ bản ở frontend, nhưng chưa có trang quản trị, sao lưu PostgreSQL, CI/CD staging và test E2E.
- Chưa thể chứng minh chỉ tiêu calibration, fairness và hiệu năng khi chưa có kết quả chạy pipeline mới.
- Rate limiter hiện chỉ hoạt động từng tiến trình, không thay thế gateway/Redis trong production.

**Trạng thái:** bản vá tích hợp nhằm phục vụ tiếp tục phát triển và kiểm thử, KHÔNG phải hệ thống production-ready.
