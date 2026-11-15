# Cài đặt và chạy thử (V22)

## 1. Chuẩn bị
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-boosting.txt
cd frontend && npm install && cd ..
docker compose up -d db                                   # hoặc dùng PostgreSQL có sẵn
cp .env.example .env
```
Sửa `.env`: `DATABASE_URL=postgresql+psycopg://credit_user:<mật khẩu>@localhost:5432/credit_risk` (khớp `POSTGRES_PASSWORD`), `JWT_SECRET` = chuỗi ngẫu nhiên dài (`python -c "import secrets;print(secrets.token_hex(32))"`).

## 2. CSDL
```bash
alembic upgrade head          # gồm 0019: bảng segmentation_reports và cột predictions.ensemble
python scripts/seed_rbac.py   # 4 vai trò và các quyền
python scripts/create_test_accounts.py   # chỉ dev: admin_test, staff_test, analyst_test, khach_test (mật khẩu mặc định Test@12345)
python scripts/build_segmentation_report.py --save-db      # báo cáo phân khúc PCA vs không PCA
python scripts/pca_prediction_experiment.py                # thí nghiệm PCA ở bước dự báo (tự thêm XGBoost nếu có)
```
Models đã huấn luyện có sẵn trong `models/` (v4 cho model 1, `models/v20` cho model 2). Huấn luyện lại model 2: `python scripts/train_model2.py --csv <application_train.csv>`.

## 3. Chạy
```bash
uvicorn backend.main:app --port 8000          # từ thư mục gốc
cd frontend && npm run dev                    # http://localhost:5173
```
Tài khoản đăng ký tự do luôn là USER. Hệ thống không tạo tài khoản mặc định; `create_test_accounts.py` chỉ dành cho môi trường thử nghiệm (từ chối chạy khi APP_ENV=production) và phải đổi mật khẩu/xoá trước khi triển khai thật.

## Quy tắc hồ sơ khách hàng
- Dự đoán ẩn danh kèm SĐT/Gmail/họ tên vẫn lưu khách hàng mới (dữ liệu khách hàng và dự đoán luôn được lưu).
- Khách đã đăng nhập: `PUT /api/v1/customers/me` (hoặc khung "Hồ sơ của tôi" ở trang Lịch sử) chỉ ĐIỀN Ô TRỐNG của chính hồ sơ mình; đã có SĐT thì thêm Gmail vẫn là cùng một khách hàng, không tạo hồ sơ mới. Giá trị đã có không bị ghi đè; SĐT/Gmail đang thuộc hồ sơ khác bị bỏ qua.
- Dự đoán của người đã đăng nhập luôn gắn vào hồ sơ của họ và cũng chỉ điền ô trống.
- Đăng nhập được bằng username, email tài khoản, hoặc SĐT/Gmail trong hồ sơ (một trong hai là đủ).
- Dự đoán ẩn danh trùng SĐT/Gmail của hồ sơ đã có: dự đoán vẫn lưu nhưng KHÔNG gắn vào hồ sơ đó và không sửa nó (vì chưa xác minh chủ sở hữu, tránh người lạ chiếm hoặc sửa hồ sơ).

## 4. Kiểm tra
```bash
python scripts/smoke_test.py
SMOKE_ADMIN_USER=... SMOKE_ADMIN_PASS=... SMOKE_ANALYST_USER=... SMOKE_ANALYST_PASS=... python scripts/smoke_test.py
python -m pytest tests -q
```
Smoke test kiểm tra 401/403/200 theo vai trò, luồng model 1 + 2, và các đầu vào sai (422).

## 5. Ma trận phân quyền (nguồn: scripts/seed_rbac.py)
| Quyền | USER | STAFF | ANALYST | ADMIN |
|---|---|---|---|---|
| Tạo/đọc dự đoán của mình | ✓ | ✓ | ✓ | ✓ |
| Xem lịch sử mọi người | – | – | ✓ | ✓ |
| Tra cứu khách hàng | – | ✓ | ✓ | ✓ |
| Sửa hồ sơ khách | – | ✓ | – | ✓ |
| Phân tích chuyên sâu: phân khúc PCA, SHAP và what-if, khách hàng trên web, tổng quan (`ANALYTICS_VIEW`) | – | ✓ | ✓ | ✓ |
| Kiểm định và so sánh mô hình (`MODEL_COMPARE_VIEW`) | – | – | ✓ | ✓ |
| Nhật ký, quản lý người dùng | – | – | – | ✓ |

## Khách hàng thấy gì
- Khách (kể cả chưa đăng nhập): form dự đoán, kết quả (xác suất, mức rủi ro, điểm), thanh phân bổ thu nhập nếu khai phần mở rộng và **ghi chú về thông tin dùng trong dự báo**. Không thấy trang phân khúc, SHAP, vận hành.
- Đăng nhập: thêm Lịch sử cá nhân (ngày giờ dự đoán, mức rủi ro, PD, điểm), Hồ sơ của tôi, và 3 yếu tố tác động chính của từng lần dự đoán.
- STAFF/ANALYST/ADMIN: thêm phân tích chuyên sâu (khối PD model 1/2/cuối, SHAP, phân khúc PCA, đánh giá chặt); ANALYST/ADMIN thêm kiểm định mô hình; ADMIN thêm người dùng và nhật ký.
- Sau khi đổi ma trận quyền: chạy lại `python scripts/seed_rbac.py` và đăng nhập lại để nhận quyền mới.
