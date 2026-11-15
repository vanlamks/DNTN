# Hướng dẫn chạy từ A đến Z (Windows 10/11)

Làm lần lượt từng bước. Mọi lệnh gõ trong PowerShell. Bước nào có dấu ✔ là điểm kiểm tra: không đạt thì dừng và gửi lỗi, đừng làm tiếp.

## Bước 0. Cài phần mềm (một lần)
| Phần mềm | Phiên bản | Ghi chú |
|---|---|---|
| Python | 3.11 (khuyến nghị) | Khi cài tick "Add python.exe to PATH" |
| Node.js | 18 hoặc 20 LTS | kèm npm |
| PostgreSQL | 16 | Trong trình cài đặt chọn kèm **pgAdmin 4**; nhớ mật khẩu user `postgres` và cổng 5432 |
| Git | tuỳ chọn | |

✔ Kiểm tra: `python --version`, `node --version`, `npm --version` đều in ra phiên bản.

## Bước 1. Giải nén dự án
Giải nén `credit-risk-v40.zip`, mở PowerShell tại thư mục `credit-risk-v6`:
```powershell
cd D:\duong-dan\credit-risk-v6
```

## Bước 2. Tạo CSDL bằng pgAdmin 4
1. Mở pgAdmin 4, nhập mật khẩu master nếu được hỏi, kết nối server PostgreSQL 16.
2. Chuột phải **Login/Group Roles** → Create → Login/Group Role. Tab General: Name = `credit_user`. Tab Definition: đặt mật khẩu (ví dụ `MatKhau123`). Tab Privileges: bật **Can login**. Save.
3. Chuột phải **Databases** → Create → Database. Database = `credit_risk`, Owner = `credit_user`. Save.

Cách khác, không cần giao diện: mở **Query Tool** của pgAdmin (kết nối bằng `postgres`) và chạy:
```sql
CREATE USER credit_user WITH PASSWORD 'MatKhau123';
CREATE DATABASE credit_risk OWNER credit_user;
```
✔ Kiểm tra: trong pgAdmin thấy database `credit_risk` (chưa có bảng là bình thường).

## Bước 3. Môi trường Python
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-boosting.txt
```
Nếu PowerShell báo không cho chạy script: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` rồi kích hoạt lại.

✔ Kiểm tra: `python -c "import fastapi, xgboost, lightgbm, sqlalchemy, psycopg; print('OK')"` in `OK`.

## Bước 4. Tạo file `.env`
```powershell
Copy-Item .env.example .env
python -c "import secrets;print(secrets.token_hex(32))"
```
Mở `.env` bằng Notepad, sửa 2 dòng (mật khẩu khớp Bước 2):
```
DATABASE_URL=postgresql+psycopg://credit_user:MatKhau123@localhost:5432/credit_risk
JWT_SECRET=<dán chuỗi 64 ký tự vừa in ra>
```
Lưu ý: nếu mật khẩu có ký tự đặc biệt như `@`, `:`, `/`, `#` thì phải mã hoá URL (ví dụ `@` thành `%40`). Cách dễ nhất là đặt mật khẩu chỉ gồm chữ và số.

Tuỳ chọn trong `.env` (có thể bỏ qua):
```
MODEL2_WEIGHT=0.5      # 0 = tắt mô hình 2
PD_ODDS_FACTOR=1       # 1 = PD khớp số liệu trong báo cáo; mặc định trong mã là 0.5
```

## Bước 5. Tạo bảng và dữ liệu nền
```powershell
alembic upgrade head
py -m scripts.seed_rbac
python scripts/create_test_accounts.py
```
✔ Kiểm tra: trong pgAdmin, refresh `credit_risk` → Schemas → public → Tables phải có các bảng (users, customers, predictions...). Lệnh cuối tạo 4 tài khoản thử: `admin_test`, `staff_test`, `analyst_test`, `khach_test`, mật khẩu mặc định `Test@12345` (in ra màn hình).

Tuỳ chọn, để trang phân khúc có báo cáo:
```powershell
python scripts/build_segmentation_report.py --save-db
```

## Bước 6. Chạy backend
```powershell
uvicorn backend.main:app --port 8000
```
✔ Kiểm tra: mở http://localhost:8000/docs thấy Swagger. Để cửa sổ này chạy, mở cửa sổ PowerShell mới cho bước sau.

## Bước 7. Chạy frontend
```powershell
cd D:\duong-dan\credit-risk-v6\frontend
npm install
npm run dev
```
Mở http://localhost:5173. Nếu npm báo lỗi thiếu `@rollup/rollup-win32-x64`: xoá thư mục `node_modules` rồi chạy lại `npm install`.

✔ Kiểm tra: trang web hiện form dự báo. Đăng nhập thử bằng `admin_test` / `Test@12345`.

## Bước 8. Kiểm tra toàn hệ thống
Cửa sổ PowerShell thứ ba (đã kích hoạt `.venv`), backend vẫn đang chạy:
```powershell
python scripts/smoke_test.py
python -m pytest tests -q
```
✔ Kết quả mong đợi: smoke test thoát không lỗi; pytest không có test đỏ. Nếu có test đỏ, chụp màn hình toàn bộ phần lỗi và gửi lại.

## Bước 8b. Tạo dự đoán mẫu chia vào 4 cụm PCA
Backend vẫn đang chạy ở cổng 8000:
```powershell
python scripts/seed_demo_predictions.py --dry-run    # xem trước, không ghi DB
python scripts/seed_demo_predictions.py              # gọi API, lưu 10 dự đoán vào PostgreSQL
python scripts/seed_demo_predictions.py --n 40 --spread-days 14   # khuyên dùng để chụp ảnh: 40 dự đoán rải trong 14 ngày
```
Chỉ chạy MỘT trong hai lệnh lưu (chạy nhiều lần sẽ tạo thêm dự đoán). Tùy chọn `--spread-days` ghi lùi ngày tạo vào DB để trang Vận hành có biểu đồ xu hướng nhiều ngày; đây là dữ liệu mẫu, báo cáo cần ghi rõ.
Script lấy khách thật từ tập kiểm tra UCI (chia cụm 0/1/2/3 theo tỷ lệ 3:2:3:2, có cả khách vỡ nợ thật), in bảng gồm cụm PCA, cụm không PCA, PD có PCA và không PCA, PD của mô hình 1 trên web, mức rủi ro, nhãn thực tế. Bảng cũng lưu ở `outputs\demo_predictions.csv`. Dự đoán lưu ẩn danh, xem được ở trang Phân khúc và phần phân tích khi đăng nhập `admin_test`.
✔ Kiểm tra: cuối bảng in `Đã lưu vào DB: N/N` và `Cụm PCA khớp với API: N/N` (N là số dự đoán đã chọn).

## Bước 9. Build frontend (kiểm tra bản production)
```powershell
cd frontend
npm ci
npm run build
```
✔ Kiểm tra: có file `frontend\dist\index.html`.

## Bước 10. Chạy lại các thí nghiệm cho báo cáo (tuỳ chọn)
```powershell
python scripts/pca_prediction_experiment.py          # so sánh có/không PCA, tự thêm XGBoost và LightGBM
python scripts/segment_prediction_experiment.py --xgboost
python scripts/gmm_vs_kmeans.py
python scripts/train_model2.py --csv D:\duong-dan\application_train.csv   # cần file Home Credit
```
Kết quả nằm trong thư mục `outputs`. Gửi `outputs\pca_prediction\results.json` và `outputs\segment_prediction\results.json` để cập nhật báo cáo.

## Bước 11. Chụp ảnh cho báo cáo
Sau khi chạy ổn, chụp: form dự báo, trang kết quả (PD, mức rủi ro), mô hình 2 khi có nhập thêm thông tin, SHAP, phân khúc PCA, lịch sử, trang quản trị (đăng nhập `admin_test`), Swagger, bảng trong pgAdmin (ERD: chuột phải database → ERD For Database), kết quả `pytest` và `smoke_test`.

## Lỗi thường gặp
| Lỗi | Cách xử lý |
|---|---|
| `password authentication failed` | Sai mật khẩu trong `DATABASE_URL`, hoặc mật khẩu có ký tự đặc biệt chưa mã hoá |
| `connection refused` cổng 5432 | PostgreSQL chưa chạy: Services → postgresql-x64-16 → Start |
| `database "credit_risk" does not exist` | Chưa làm Bước 2 |
| `ModuleNotFoundError` | Chưa kích hoạt `.venv` hoặc chưa cài requirements |
| Trang web không gọi được API | Backend chưa chạy ở cổng 8000 |
| Đăng nhập báo thiếu quyền sau khi sửa quyền | Chạy lại `py -m scripts.seed_rbac` rồi đăng nhập lại |
| `alembic` báo nhiều head | Chạy `alembic heads` và gửi kết quả |

Lưu ý: toàn bộ hướng dẫn này chưa được chạy thử trên máy Windows thật có PostgreSQL (môi trường của mình không có). Nếu bước nào lệch, gửi lỗi để mình sửa.

## Quên mật khẩu / đổi mật khẩu

- Người dùng: Đăng nhập → "Quên mật khẩu?" → nhập tên tài khoản hoặc email → nhận liên kết (hiệu lực 15 phút, dùng một lần) → đặt mật khẩu mới.
- Đã đăng nhập: trang Lịch sử → thẻ "Đổi mật khẩu".
- ADMIN: Quản lý người dùng → nút "Đặt lại" tạo mật khẩu tạm (hiện một lần) cho tài khoản không có email.
- Cấu hình gửi mail bằng Gmail miễn phí: bật xác minh 2 bước, tạo Mật khẩu ứng dụng tại https://myaccount.google.com/apppasswords, điền `SMTP_USER` (địa chỉ Gmail) và `SMTP_PASSWORD` (16 ký tự) trong `.env`, rồi khởi động lại backend. Gmail giới hạn khoảng 500 thư/ngày, đủ cho đồ án.
- Chưa cấu hình SMTP: backend in liên kết đặt lại ra cửa sổ chạy uvicorn (dùng để thử khi chưa có mail).

## Mở ra Internet bằng ngrok (demo, không cần thuê máy chủ)

Một đường hầm duy nhất tới frontend; frontend tự chuyển `/api` về backend nên không vướng CORS.

1. Cài ngrok (https://ngrok.com/download), tạo tài khoản miễn phí, chạy một lần: `ngrok config add-authtoken <token>`.
2. Cửa sổ 1 – backend: `py -m uvicorn backend.main:app --port 8000`
3. Cửa sổ 2 – frontend bản build (ổn định hơn `npm run dev`):
   `cd frontend` → `npm run build` → `npm run preview`
4. Cửa sổ 3: `ngrok http 4173` → copy địa chỉ `https://xxxx.ngrok-free.app`.
5. Gửi địa chỉ đó cho hội đồng/bạn bè. Lần đầu ngrok hiện trang cảnh báo, bấm "Visit Site".
6. Muốn email quên mật khẩu trỏ đúng địa chỉ công khai: đặt `FRONTEND_URL=https://xxxx.ngrok-free.app` trong `.env` rồi khởi động lại backend.

Lưu ý: máy bạn phải bật và đang chạy cả ba cửa sổ; gói miễn phí đổi địa chỉ mỗi lần chạy lại (có thể xin 1 tên miền tĩnh miễn phí trong dashboard ngrok). Đây là demo, không phải triển khai thật: đừng đưa dữ liệu khách thật lên khi chưa có HTTPS cố định và quản lý bí mật đúng cách.

## Yêu cầu đặt lại mật khẩu cho ADMIN và chỉnh phân quyền

- Cập nhật CSDL một lần: `alembic upgrade head` (thêm bảng `password_reset_requests`).
- Khách không có email bấm "Quên mật khẩu" → yêu cầu hiện ở khung "Yêu cầu đặt lại mật khẩu đang chờ" trong Quản lý người dùng. ADMIN gọi lại SĐT đã đăng ký để xác minh, bấm "Đặt lại", đọc mật khẩu tạm (hiện một lần) cho khách.
- Bảng phân quyền: tích/bỏ tích ô của USER/STAFF/ANALYST rồi bấm "Lưu thay đổi" (cột ADMIN bị khoá). Người dùng bị ảnh hưởng đăng nhập lại để có hiệu lực.
- `py -m scripts.seed_rbac` giờ KHÔNG ghi đè chỉnh sửa của admin (chỉ cấp quyền cho quyền mới). Muốn đưa ma trận về mặc định: `py -m scripts.seed_rbac --force`.
- Nếu STAFF chưa thấy trang so sánh/hiệu chỉnh/phân bổ: chạy `--force` một lần, hoặc tích trực tiếp trên giao diện.
