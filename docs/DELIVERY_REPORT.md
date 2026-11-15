# Báo cáo bàn giao bản tích hợp — 08/11/2026

## Tệp kiểm tra
- `backend-v3.zip`: 12 module Python + migration V3, KHÔNG có toàn bộ project.
- `a(1).zip`: project đầy đủ hơn, bao gồm frontend React, backend cũ, src pipeline, artifacts.
- `dataset_credit_v2(1).xlsx`: 4 sheet data, data_dictionary, cleaning_log, new_fields_template. Cấu trúc 30.000 dòng, 26 cột; có AUDIT_AGE/SEX/EDUCATION/MARRIAGE và IS_DUPLICATE. Không giống schema train hiện tại (SHA-256 khác).
- Tài liệu 24/10 và ROADMAP 01/11: mục tiêu P0-P2, gate G0-G7.

## Nội dung mã đã thay đổi
1. Ghép V3 vào project, khôi phục module `rbac.py`, `audit.py`, `rate_limit.py` bị thiếu; bật routes auth & protected.
2. Chặn public customer overwrite, sửa claim UPDATE nguyên tử, xử lý định dạng số điện thoại VN cơ bản.
3. Bổ sung permission cho Results, Customer lookup và SHAP; ẩn exception PostgreSQL; giới hạn CORS; giảm thông tin health.
4. Pydantic: validate PAY_-2..9, PAY_AMT không âm, LIMIT_BAL tối đa 1.000.000, không cho trường thêm.
5. Thêm migration RBAC nền bị thiếu, seed 4 role/12 permission; test import/test API không cần DB.
6. Chỉnh `src/models/factory.py` bỏ class_weight='balanced' cho training sau này; thêm utility để đo Brier, ECE, risk levels.

## Phần chưa hoàn thành
- Không chạy lại pipeline 5 seeds, calibrators, ablation, kiểm định thuật toán, fairness và dashboard 4 mô hình. Đầu ra tính toán trong báo cáo cũ **không đại diện** cho pipeline mới.
- Không chạy migration/test kết nối trên PostgreSQL thật; chưa xác nhận rollback/restore.
- Chưa hoàn thành mã hoá định danh/blind index, phân quyền giao diện người dùng, kiểm thử build frontend và OTP, E2E/CI/CD, monitoring.
- Không nên triển khai hệ thống hiện tại cho người dùng thực hoặc quyết định tín dụng.

## Thứ tự tiếp theo
1. Cài toàn bộ dependencies (đặc biệt bcrypt) trên Python 3.11, cấu hình PostgreSQL staging, chạy migration, seed quyền.
2. Thử luồng ẩn danh -> đăng ký -> nhận lịch sử -> kiểm thử phân quyền với DB.
3. Chốt data dictionary, loại các cột nhạy cảm trong pipeline, train lại 5 seeds có calibration và kiểm tra leakage.
4. Xây admin API + frontend từ số liệu chạy mới; chạy E2E, backup và chuẩn bị demo bảo vệ.

## Kiểm thử bổ sung
- `python -m pytest -q tests/test_integration.py`: 4 passed.
- `python -m compileall`: thành công.
- `python -m alembic heads`: một head (`3f74a1bbcc26`).
- JSX mới parse thành công bằng Babel Parser. Frontend Vite build **chưa kiểm chứng được** trong container vì `@rollup/rollup-linux-x64-gnu` chưa được cài (node_modules bản Windows); cần chạy `npm ci && npm run build` trên môi trường cài dependency đầy đủ.
