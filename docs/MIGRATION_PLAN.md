# Migration và dữ liệu thật

**Không chạy trực tiếp lên PostgreSQL production trước khi backup.**

## Kiểm tra
`python -m alembic heads` phải trả đúng một revision `3f74a1bbcc26`.
Migration `b103c40fb4d7` được bổ sung để lấp đoạn V3 thiếu giữa `44dca0c9ef51` và `3f74a1bbcc26`.

1. Sao lưu: `pg_dump --format=custom --file=backup_credit.dump credit_risk`.
2. Chạy trên bản sao DB staging: `python -m alembic upgrade head`.
3. Chạy `python scripts/seed_rbac.py` sau khi đặt DATABASE_URL.
4. Kiểm thử đăng ký, đăng nhập, claim và đọc dữ liệu theo quyền.
5. Thử rollback trên bản sao staging (cẩn thận nếu dữ liệu mới đã phát sinh).

**Chưa triển khai** migration mù `phone_bidx`/`email_bidx`/`national_id_bidx`: cần thiết kế backfill từ plaintext, kiểm tra trùng sau chuẩn hóa, áp UNIQUE trước khi xóa cột cũ; sau đó mới mã hóa cột giá trị bằng Fernet/AES-GCM. Khóa HMAC và mã hóa phải được quản lý ngoài code. Không được sử dụng dữ liệu cá nhân thật ở bản demo hiện tại.
