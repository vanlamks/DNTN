# Credit Risk PCA

**Ứng dụng Machine Learning trong đánh giá và dự báo rủi ro tín dụng khách hàng theo tiếp cận phân khúc dựa trên PCA và phân cụm**

Đồ án tốt nghiệp, Khoa Công nghệ thông tin, Trường Đại học Tài nguyên và Môi trường TP.HCM.
Sinh viên: Trần Văn Lâm (MSSV 1150080102, lớp 11_ĐH_CNPM2, khoá 2022-2026). GVHD: TS. Dương Thị Thúy Nga.

## 1. Tổng quan

| Thành phần | Nội dung |
|---|---|
| Mô hình 1 (cốt lõi) | XGBoost + hiệu chỉnh isotonic, huấn luyện trên UCI *Default of Credit Card Clients* (30.000 khách, Đài Loan 2005); `models/v4` |
| Phân khúc (cốt lõi) | Chuẩn hoá, PCA, K-Means k = 4 (chọn bằng quét k = 2 đến 8); `models/v4/segmenter.joblib` |
| Mô hình 2 (mở rộng, tuỳ chọn) | HistGradientBoosting trên Home Credit; chỉ tính khi người dùng nhập thêm thông tin (thu nhập, nhà ở, xe...), khi đó dịch PD của mô hình 1 một lượng có giới hạn (`MODEL2_WEIGHT=0,5`, tối đa ±1,5 log-odds); không nhập thì PD cuối bằng PD mô hình 1; đặt `MODEL2_WEIGHT=0` để tắt |
| Giải thích | SHAP theo từng khách hàng; điểm tín dụng theo thang PDO; 5 mức rủi ro |
| Kịch bản dự báo | Thay đổi đầu vào (hạn mức, dư nợ, số tiền trả, số tháng trễ) để xem PD thay đổi; không ghi cơ sở dữ liệu |
| Hệ thống | FastAPI + SQLAlchemy 2 + PostgreSQL; React 18 + Vite; JWT, RBAC 4 vai trò, nhật ký truy vết, giới hạn tần suất |

Kết luận thực nghiệm chính (xem báo cáo trong `docs/`): AUC mô hình 1 = 0,784 ± 0,009 (5 hạt giống); PCA làm giảm AUC dự báo (15/15 fold) nên chỉ dùng cho phân khúc; dự báo riêng từng phân khúc không tốt hơn mô hình chung; nhóm trễ hạn kéo dài (khoảng 11% khách) vỡ nợ gấp ba mức chung. Kết quả tính trên dữ liệu công khai năm 2005, đây là sản phẩm học thuật, không phải hệ thống chấm điểm đã kiểm định để cho vay thật.

## 2. Cấu trúc thư mục

```
backend/        FastAPI: api/routes, api/schemas, services, core
src/            Mô hình, đặc trưng, phân khúc, scoring, kịch bản (src/scenario), persistence
models/         Artifact đã huấn luyện (v4 cho mô hình 1 và phân khúc, v20 cho mô hình 2)
migrations/     Alembic
scripts/        seed_rbac, create_test_accounts, seed_demo_predictions, train_segmenter, cluster_k_sweep, thí nghiệm PCA, smoke_test
frontend/       React 18 + Vite (pages, components, services, i18n)
tests/          Kiểm thử pytest
docs/           SETUP.md, V40_CONSOLIDATED.md, báo cáo đồ án (docx), thẻ mô hình và dữ liệu
```

## 3. Chạy nhanh

Hướng dẫn từng bước cho Windows và pgAdmin 4: `docs/HUONG_DAN_CHAY.md` (chạy từ A đến Z). Phân quyền và quy tắc hồ sơ: `docs/SETUP.md`.

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-boosting.txt
cp .env.example .env                                     # sửa DATABASE_URL, JWT_SECRET
alembic upgrade head
python scripts/seed_rbac.py
python scripts/create_test_accounts.py                   # chỉ môi trường thử
uvicorn backend.main:app --reload --port 8000            # Swagger: http://localhost:8000/docs
cd frontend && npm install && npm run dev                # http://localhost:5173
```

Kiểm tra: `python scripts/smoke_test.py` (backend đang chạy) và `python -m pytest tests -q`.

Huấn luyện lại bộ xếp nhóm phân khúc (tạo `segmenter.joblib` và `segmenter.sha256`):
`python -m scripts.train_segmenter`.

## 4. Vai trò và quyền

| Vai trò | Dự báo, kịch bản | Lịch sử | Tổng quan, phân khúc | Quản trị |
|---|---|---|---|---|
| Khách vãng lai | có | không | không | không |
| USER | có | của mình | không | không |
| STAFF | có | có | có (thấy phân khúc) | không |
| ANALYST | có | có | có, thêm giải thích và giám sát mô hình | không |
| ADMIN | có | có | có | người dùng, vai trò, nhật ký |

## 5. Ghi chú khoa học

- PCA, K-Means, bộ chuẩn hoá chỉ `fit` trên tập huấn luyện trong thí nghiệm; bộ xếp nhóm phục vụ fit trên toàn bộ 30.000 hồ sơ UCI (học không giám sát), cắt ±5σ trước khi chạy PCA.
- Hai không gian đặc trưng: mô hình phục vụ dùng 35 đặc trưng (không có nhân khẩu học); thí nghiệm PCA và phân khúc dùng 44 đặc trưng sau tiền xử lý.
- Mặt bằng PD của UCI (khoảng 22%) có thể lệch với danh mục thật. Tham số `PD_ODDS_FACTOR` mặc định trong code là 0,425 (đặt theo yêu cầu, không học từ dữ liệu thật). Kết quả trong báo cáo tính trên PD chưa điều chỉnh, nên muốn số trên web khớp báo cáo hãy đặt `PD_ODDS_FACTOR=1` trong `.env`.
- Với nhãn mất cân bằng (khoảng 22%), ưu tiên AUC, PR-AUC, KS, Brier, ECE hơn Accuracy.

## 6. Phiên bản

Xem `docs/V40_CONSOLIDATED.md` để biết các thay đổi từ V32 đến V39 và những việc chưa kiểm chứng.
