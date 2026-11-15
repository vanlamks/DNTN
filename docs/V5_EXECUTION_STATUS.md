# Kết quả thực thi — 5 seed, frontend, migration 17

## Huấn luyện đủ 5 seed — HOÀN THÀNH

- Lệnh: `python scripts/train_v4.py --seeds 42 7 123 2024 99 --activate`.
- Hoàn thành 20 phép huấn luyện (5 seed × LR/RF/XGBoost/LightGBM) theo **Model 1 baseline**, không phải 3 chiến lược × 4 thuật toán.
- Kết quả gốc: `outputs/v4/metrics.json`; bảng chi tiết: `outputs/v4/five_seed_detail.csv`; bảng tổng hợp: `outputs/v4/five_seed_summary.csv`.
- Model active được chọn bởi script hiện tại theo PR-AUC *cao nhất ở một lượt*, không phải kiểm định cặp trên 5 seed: `xgboost:baseline:seed7:v4`. Quy tắc này cần được duyệt lại trước khi tuyên bố mô hình tốt nhất.
- Manifest SHA-256 được sinh trong `models/v4/manifest.json`; không khuyến nghị sử dụng mô hình cho quyết định cho vay thực tế.

## Frontend — BUILD CHƯA THÀNH CÔNG

- `npm ci --no-audit --no-fund --fetch-retries=0 --fetch-timeout=12000` thất bại do không truy cập được `registry.npmjs.org` (`EAI_AGAIN`).
- `npm run build` thất bại vì `vite: not found` (chưa thể cài dependency).
- Trong môi trường có internet, chạy: `cd frontend && npm ci && npm run build`. Chưa có `dist/` hợp lệ để bàn giao.

## Migration 17 — SMOKE TEST ĐẠT, CHƯA ÁP DỤNG TRÊN POSTGRESQL THẬT

- Kiểm thử riêng revision `0017_v4_monitor` trên SQLite fixture tối thiểu: stamp `3f74a1bbcc26` → `upgrade head` → `downgrade -1` → quay lại `3f74a1bbcc26`, thành công.
- **Đây không phải** kiểm chứng migration đầy đủ hoặc chạy PostgreSQL: migration cũ dùng lệnh ALTER foreign key không tương thích SQLite. Môi trường không có PostgreSQL server, không có `DATABASE_URL` của user, cũng không có `pg_dump`.
- Khi có kết nối PostgreSQL staging, từ thư mục gốc chạy `DATABASE_URL='postgresql+psycopg://...' bash scripts/apply_migration17.sh` (yêu cầu `pg_dump`, sao lưu trước migration). KHÔNG chạy thẳng trên production chưa sao lưu.

## Tests

- `python -m pytest -q tests/test_integration.py tests/test_v4.py`: **15 passed**.
- Chưa chạy integration/E2E trên PostgreSQL, chưa xác minh frontend build, chưa kiểm định paired bootstrap ΔPR-AUC/ΔAUC giữa thuật toán.
