-- =====================================================================
-- XEM TỔNG QUAN CSDL credit_risk  (CHỈ ĐỌC - không sửa/xoá dữ liệu)
-- Cách dùng trong pgAdmin 4:
--   1) Chuột phải database credit_risk -> Query Tool
--   2) Bôi đen MỘT truy vấn (từ SELECT đến dấu ;) rồi bấm F5
--      (pgAdmin chỉ hiện kết quả của truy vấn cuối cùng nếu chạy cả file)
-- Xem sơ đồ ERD: chuột phải credit_risk -> "ERD For Database" (hoặc Tools -> ERD Tool)
-- =====================================================================


-- [1] DANH SÁCH BẢNG: số dòng, số cột, dung lượng
SELECT c.relname AS bang,
       (xpath('/row/cnt/text()',
              query_to_xml(format('SELECT count(*) AS cnt FROM %I.%I', n.nspname, c.relname), false, true, '')))[1]::text::int AS so_dong,
       (SELECT count(*) FROM information_schema.columns col
         WHERE col.table_schema = n.nspname AND col.table_name = c.relname) AS so_cot,
       pg_size_pretty(pg_total_relation_size(c.oid)) AS dung_luong
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r'
ORDER BY c.relname;


-- [2] CHI TIẾT TỪNG CỘT của mọi bảng
SELECT table_name AS bang, ordinal_position AS stt, column_name AS cot,
       data_type AS kieu, character_maximum_length AS do_dai,
       is_nullable AS cho_phep_null, column_default AS mac_dinh
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;


-- [3] KHOÁ CHÍNH, KHOÁ NGOẠI, UNIQUE, CHECK (quan hệ giữa các bảng)
SELECT conrelid::regclass AS bang,
       CASE contype WHEN 'p' THEN 'Khoa chinh' WHEN 'f' THEN 'Khoa ngoai'
                    WHEN 'u' THEN 'Duy nhat' WHEN 'c' THEN 'Check' END AS loai,
       conname AS ten_rang_buoc,
       pg_get_constraintdef(oid) AS dinh_nghia
FROM pg_constraint
WHERE connamespace = 'public'::regnamespace AND contype IN ('p', 'f', 'u', 'c')
ORDER BY conrelid::regclass::text, contype, conname;


-- [4] CHỈ MỤC (index)
SELECT tablename AS bang, indexname AS ten_index, indexdef AS dinh_nghia
FROM pg_indexes
WHERE schemaname = 'public'
ORDER BY tablename, indexname;


-- [5] PHIÊN BẢN DI TRÚ (Alembic) hiện tại - phải là 0019_ensemble
SELECT * FROM alembic_version;


-- [6] TÀI KHOẢN VÀ VAI TRÒ
SELECT u.id, u.username, u.email, u.status,
       string_agg(r.code, ', ' ORDER BY r.code) AS vai_tro,
       u.created_at
FROM users u
LEFT JOIN user_roles ur ON ur.user_id = u.id
LEFT JOIN roles r ON r.id = ur.role_id
GROUP BY u.id
ORDER BY u.id;


-- [7] MA TRẬN PHÂN QUYỀN: mỗi quyền thuộc những vai trò nào (1 = có)
SELECT p.code AS quyen,
       max((r.code = 'USER')::int)    AS "USER",
       max((r.code = 'STAFF')::int)   AS "STAFF",
       max((r.code = 'ANALYST')::int) AS "ANALYST",
       max((r.code = 'ADMIN')::int)   AS "ADMIN"
FROM permissions p
LEFT JOIN role_permissions rp ON rp.permission_id = p.id
LEFT JOIN roles r ON r.id = rp.role_id
GROUP BY p.code
ORDER BY p.code;


-- [8] KHÁCH HÀNG (hồ sơ) và tài khoản gắn kèm
SELECT c.id, c.full_name, c.phone, c.email, c.national_id,
       c.user_id, u.username AS tai_khoan, c.created_at, c.updated_at
FROM customers c
LEFT JOIN users u ON u.id = c.user_id
ORDER BY c.id;


-- [9] CÁC DỰ ĐOÁN GẦN NHẤT (kèm model 1, model 2, PD cuối, chủ sở hữu)
SELECT p.id, p.created_at,
       p.created_by, p.claimed_by, p.customer_id,
       round(p.probability_default::numeric, 4) AS pd_cuoi,
       round(p.pd_calibrated::numeric, 4)       AS pd_goc_uci,
       p.credit_score, p.risk_level, p.risk_label, p.segment,
       (p.ensemble::jsonb ->> 'used')     AS dung_model2,
       (p.ensemble::jsonb ->> 'pd1')      AS pd1,
       (p.ensemble::jsonb ->> 'pd2')      AS pd2,
       (p.ensemble::jsonb ->> 'pd_final') AS pd_cuoi_ensemble,
       (p.applicant_context IS NOT NULL)  AS co_phan_mo_rong,
       p.model_version
FROM predictions p
ORDER BY p.id DESC
LIMIT 50;


-- [10] XEM ĐẦU VÀO ĐÃ LƯU CỦA MỘT DỰ ĐOÁN (đổi số id)
SELECT id, input_data, applicant_context, ensemble
FROM predictions
WHERE id = 1;


-- [11] THỐNG KÊ DỰ ĐOÁN THEO MỨC RỦI RO
SELECT risk_level AS muc, risk_label AS nhan, count(*) AS so_luot,
       round(avg(probability_default)::numeric, 4) AS pd_trung_binh,
       round(avg(credit_score)::numeric, 1)        AS diem_trung_binh
FROM predictions
GROUP BY risk_level, risk_label
ORDER BY risk_level;


-- [12] THỐNG KÊ THEO NGÀY
SELECT created_at::date AS ngay, count(*) AS so_luot
FROM predictions
GROUP BY 1
ORDER BY 1 DESC;


-- [13] NHẬT KÝ AUDIT GẦN NHẤT (ai làm gì, thành công hay bị từ chối)
SELECT a.id, a.created_at, u.username, a.action, a.resource, a.resource_id,
       a.success, a.endpoint, a.http_method
FROM audit_logs a
LEFT JOIN users u ON u.id = a.user_id
ORDER BY a.id DESC
LIMIT 50;


-- [14] KẾT QUẢ HUẤN LUYỆN / BÁO CÁO PHÂN KHÚC ĐÃ LƯU
SELECT id, seed, n_train, n_features, n_components, chosen_space,
       round(silhouette_pca::numeric, 4) AS silhouette_pca,
       round(silhouette_raw::numeric, 4) AS silhouette_raw,
       round(ari::numeric, 4) AS ari, created_at
FROM segmentation_reports
ORDER BY id DESC;
