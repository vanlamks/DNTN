# Credit Risk PCA — Integrated V3 (development build)

**Không dùng cho quyết định tín dụng thật**. Chưa đạt tất cả gate trong ROADMAP.

## Khởi tạo (Python 3.11, PostgreSQL)
1. Tạo virtualenv, chạy `pip install -r requirements.txt` và `pip install -r requirements-boosting.txt`.
2. Sao chép `.env.example` thành `.env`, thay DATABASE_URL, JWT_SECRET bằng giá trị riêng (không commit).
3. `alembic heads`, rồi `alembic upgrade head` sau khi sao lưu DB.
4. `python scripts/seed_rbac.py`.
5. Các artifact trong `models/` là phiên bản cũ; chúng chưa được calibration. Chạy lại pipeline trước khi tin cậy PD.
6. `uvicorn backend.main:app --reload --port 8000`, `cd frontend && npm ci && npm run dev`.
7. `pytest tests -q`.

## API
- `POST /api/v1/predict` không cần đăng nhập, lưu kết quả và có thể cấp claim token.
- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`.
- `GET /api/v1/my-predictions`: xác thực JWT; chỉ lịch sử của chính chủ tài khoản.
- `GET /api/v1/results/*`: cần PREDICTION_HISTORY_READ.
- `GET /api/v1/customers/lookup`: cần CUSTOMER_READ.
- `POST /api/v1/explain`: cần MODEL_COMPARE_VIEW; SHAP thô chỉ phân tích viên/quản trị.

Xem `docs/DELIVERY_REPORT.md`, `docs/INTEGRATION_STATUS.md`, `docs/MIGRATION_PLAN.md`.
