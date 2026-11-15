# Báo cáo triển khai V4 trên nền Backend V3 — 08/11/2026

## Những phần đã thực hiện

- Nâng validation đầu vào: từ chối NaN/Infinity, PAY ngoài [-2,9], PAY_AMT âm, LIMIT_BAL >1.000.000; đặt giới hạn demo BILL_AMT/PAY_AMT. Whitelist định danh, không nhận CCCD ở request mới. Lưu ý: giới hạn tiền là quy tắc demo, chưa được xác nhận là miền huấn luyện chính xác cho mọi cột.
- Pipeline baseline mới `scripts/train_v4.py`: chia train / calibration / test theo nhãn trước khi xử lý đặc trưng; median/scaler chỉ fit tập fit; bỏ 4 biến nhân khẩu (SEX, EDUCATION, MARRIAGE, AGE) khỏi X; 35 biến hành vi; bỏ class_weight balanced; 4 thuật toán; hiệu chỉnh Platt/Isotonic, Brier/ECE, dải PD và 5 mức rủi ro; kiểm tra công bằng nhóm theo tập test. Dữ liệu nguồn: `data/raw/dt.xlsx`, KHÔNG dùng dữ liệu dự đoán từ web để train.
- Bootstrap 200 lần trên cùng test để tính CI 95% của AUC. Đây là độ bất định của **thống kê mô hình**, không phải confidence interval đáng tin cậy cho mỗi hồ sơ; việc trả confidence cho khách hàng cần mô hình không chắc chắn được kiểm định riêng.
- SHAP TreeExplainer kiểm tra được với mô hình LightGBM. SHAP giải thích đóng góp **điểm dự đoán thô**, không đảm bảo chống tấn công và không phải diễn giải trực tiếp xác suất sau hiệu chỉnh. API SHAP hiện bị khóa theo permission ở backend.
- SHA-256 manifest cho 4 artifact; `V4_ACTIVE=1` bắt buộc kiểm tra hash và feature_version rồi mới nạp. Không nạp joblib từ người dùng.
- Migration phiên bản 17 (`0017_v4_monitor`) nối trực tiếp head V3 `3f74a1bbcc26`: bảng model_artifacts, model_calibration, score_distribution, group_metrics; cột bổ sung predictions, pipeline_runs, segment_profiles.
- 4 endpoint dashboard permission-protected lấy số liệu offline trong `outputs/v4/metrics.json`. Frontend thêm trang `/models` với 4 thẻ và biểu đồ. Số liệu **không** lấy giả từ database, nguồn được ghi rõ; chưa hoàn thiện luồng đồng bộ kết quả train vào database.
- Sửa lựa chọn địa chỉ IP: không tin `X-Forwarded-For` trực tiếp từ client để tránh giả mạo audit.

## Đã xác minh

- `python -m pytest -q tests/test_integration.py tests/test_v4.py`: kiểm thử đơn vị + bảo mật route.
- `python -m alembic heads`: đúng 1 head `0017_v4_monitor`.
- `python -m compileall -q src backend`: cú pháp Python hợp lệ.
- 4 mô hình/1 seed (42) train thành công, metrics thật trong outputs; LightGBM đã kích hoạt bằng mô hình đã hiệu chỉnh và manifest SHA-256. Inference và SHAP V4 chạy thử thành công.

## Chưa hoàn tất / cần thực hiện tại môi trường triển khai

1. **Không hoàn thành 5 seed.** Lần chạy 5 seed vượt giới hạn thời gian; không dùng số của một seed để suy ra độ ổn định. Chạy `python scripts/train_v4.py --seeds 42 7 123 2024 99 --activate` trên máy có đủ tài nguyên.
2. **Chưa build thành công frontend**: `npm ci --offline` thiếu dependency trong cache, `npm ci` online bị timeout; `npm run build` thiếu vite. Chạy trong môi trường có registry: `cd frontend && npm ci && npm run build`.
3. **Chưa chạy migration trên PostgreSQL**. Chỉ xác nhận graph revision; cần backup `pg_dump` trước, chạy upgrade trên staging, thử downgrade và khôi phục.
4. Dashboard hiện dùng file metrics offline thay vì các bảng DB v17; luồng ghi bảng DB, activate/compare live, audit lượt xem dashboard, UI phân quyền phản ứng tức thì và các endpoint admin còn lại chưa hoàn tất.
5. Chưa có kiểm thử penetration test, CI/CD, HTTPS thực tế, monitoring, OTP, mã hoá định danh + blind index. Không được dùng bản này để phê duyệt tín dụng thật.
6. Dữ liệu UCI Đài Loan 2005 không đại diện chắc chắn cho dân số vay hiện tại tại Việt Nam; các số kiểm định chỉ có nghĩa trong bộ thử nghiệm này.

## Chạy thử

```bash
pip install -r requirements.txt -r requirements-boosting.txt
python scripts/train_v4.py --seeds 42 --activate
# cấu hình DATABASE_URL (PostgreSQL staging), JWT_SECRET (không dùng secret mặc định)
python -m alembic upgrade head
python scripts/seed_rbac.py
V4_ACTIVE=1 uvicorn backend.main:app --reload
cd frontend && npm ci && npm run build
```

Mọi file `.joblib` cần là artifact tin cậy; KHÔNG nhận file .joblib không rõ nguồn. Người dùng mặc định không có quyền xem `/api/v1/admin/models/*`.
