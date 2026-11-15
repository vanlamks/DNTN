# ROADMAP SỬA ĐỔI HỆ THỐNG CREDIT RISK

**Đồ án:** Ứng dụng Machine Learning đánh giá và dự báo rủi ro tín dụng theo tiếp cận phân khúc dựa trên PCA
**Căn cứ:** Tài liệu hướng dẫn sửa đổi (24/10/2026), Pipeline v2 (17/09/2026), Báo cáo tiến độ đợt 4 (16/10/2026)
**Ngày lập roadmap:** 01/11/2026

---

## 0. Đánh giá tài liệu hướng dẫn 24/10 và các điểm bổ sung

### 0.1. Điểm mạnh (giữ nguyên)

| Điểm | Vì sao đúng |
|---|---|
| Phát hiện #1 (`class_weight='balanced'` thổi phồng PD) có bằng chứng dựng lại, AUC khớp báo cáo | Đây là lỗi gốc rễ của phân bổ mức lệch; cách chữa 2 bước (bỏ balanced → hiệu chỉnh) đúng thứ tự |
| Nguyên tắc "chốt tiêu chí trước khi nhìn số liệu" (3.7 bước 1, 5.1) | Chống chọn kết quả theo số; rất quan trọng khi bảo vệ |
| Tách P0 bảo mật (bước 1–2) khỏi P0 ML (bước 3–4) | Hai nhánh độc lập, làm song song được |
| Không gán tên phân khúc theo id, xếp hạng theo tỷ lệ vỡ nợ mỗi lần chạy | Giải quyết đúng vấn đề nhãn K-Means đổi chỗ |
| Kết luận H3 theo Bảng 5 (Segmented kém Baseline có ý nghĩa thống kê) | Trung thực với số liệu; phục vụ Model 1, giữ phân khúc cho phân tích |
| Blind index HMAC + mã hoá cột gốc, claim token băm + hết hạn | Thiết kế đúng chuẩn cho tra cứu trên dữ liệu mã hoá |

### 0.2. Điểm cần bổ sung hoặc điều chỉnh (đã đưa vào roadmap)

| # | Vấn đề trong bản 24/10 | Điều chỉnh trong roadmap | Phase |
|---|---|---|---|
| B1 | Bước 3 gộp "bỏ nhân khẩu" và "bỏ balanced" làm một; khi cập nhật Bảng 1–5 sẽ không biết thay đổi nào gây ra chênh lệch nào | Chạy **ablation 4 cấu hình** trên seed 42 (A: như cũ, B: chỉ bỏ nhân khẩu, C: chỉ bỏ balanced, D: cả hai) trước khi chạy 5 seed | 2 |
| B2 | Hiệu chỉnh tách 20% train làm tập calibration → mất 20% dữ liệu huấn luyện | Ghi rõ hai lựa chọn tương đương: (a) hold-out 20% như hướng dẫn, (b) `CalibratedClassifierCV(cv=5)` dùng toàn bộ train. Chốt một cách trong `decision_criteria.md`; Platt cho LR, isotonic cho cây | 2 |
| B3 | Bỏ SEX/EDUCATION/MARRIAGE khỏi đầu vào **không** đồng nghĩa mô hình công bằng (LIMIT_BAL, AGE vẫn có thể là biến đại diện) | Báo cáo phải nêu rõ đây là "fairness through unawareness"; bảng `group_metrics` là bắt buộc, không chỉ "nên có" | 2, 7 |
| B4 | Hệ số EDUCATION_4 = −0,744 nhiều khả năng do quy tắc gộp 0/5/6 → 4, không phải do EDUCATION thực sự có tín hiệu | Ghi vào báo cáo là lý do **thứ hai** (sau tính minh bạch/pháp lý) để bỏ; không trình bày như kết quả thực nghiệm chính | 7 |
| B5 | `prediction_service` ghi `all_model_results` khi lưu → mọi `/predict` công khai sẽ chạy 4 mô hình, tăng độ trễ ~4× | Luồng công khai chỉ chạy mô hình active; `all_model_results` tính **bất đồng bộ** sau khi trả kết quả, hoặc chỉ khi admin gọi `predict/compare` | 4 |
| B6 | Cổng mô hình trong CI chạy 3.000 dòng rồi áp ngưỡng 5.1 → ECE, mật độ mức rất nhiễu trên mẫu nhỏ, CI sẽ đỏ giả | CI chỉ kiểm **smoke**: pipeline chạy xong, PD ∈ [0,1], đơn điệu, số đặc trưng đúng. Ngưỡng 5.1 đầy đủ chạy **nightly** trên toàn bộ dữ liệu | 5 |
| B7 | Blind index chưa nói chuẩn hoá trước khi HMAC | Bắt buộc chuẩn hoá trước băm: SĐT về E.164 (`+84…`), email lowercase + trim, CCCD chỉ số. Không chuẩn hoá thì UNIQUE vô nghĩa | 1 |
| B8 | CCCD: tài liệu cho thu thập và mã hoá, nhưng đồ án demo không có nghiệp vụ nào cần CCCD | Nguyên tắc tối thiểu hoá: **không thu CCCD** ở bản bảo vệ; để cột sẵn trong schema nhưng tắt ở form. Giảm rủi ro pháp lý rõ rệt | 1 |
| B9 | Số thành phần PCA (17) được nhắc là "sẽ đổi" nhưng không nói chọn lại theo quy tắc nào | Chốt quy tắc: PC đủ giải thích ≥ 90% (hoặc 95%) phương sai, ghi vào config, không chọn tay | 2 |
| B10 | Không có khái niệm `feature_version` khớp giữa preprocessor ↔ model ↔ calibrator khi nạp | `model_loader` từ chối nạp nếu `feature_version` của 3 artifact không khớp nhau (ngoài SHA-256) | 4 |
| B11 | Theo dõi sau triển khai chỉ có PD trung bình và % mức 4–5 | Thêm **PSI** (population stability index) theo tuần trên PD và trên 3–5 đặc trưng mạnh nhất (PAY_1, MAX_DELAY, AVG_UTIL_RATIO) | 5 |
| B12 | i18n 3 ngôn ngữ cho trang Mô hình xếp P1 | Hạ xuống P2: trang quản trị chỉ cần tiếng Việt để bảo vệ; Anh/Trung làm sau | 4 |
| B13 | Chưa có **model card** và **data card** | Thêm `docs/model_card.md`, `docs/data_card.md` — cần thiết khi bảo vệ và khi nộp mã nguồn | 7 |
| B14 | Chưa có kế hoạch sao lưu đo được (RPO/RTO) | Chốt: sao lưu hàng ngày, giữ 14 bản, thử khôi phục mỗi 2 tuần; ghi thời gian khôi phục thực tế | 5 |
| B15 | Không có mốc thời gian | Roadmap chia 6 sprint × 1 tuần + 1 sprint đệm, có gate rõ; ngày thực tế điền theo lịch bảo vệ | — |

### 0.3. Những gì roadmap **không** thay đổi so với hướng dẫn

- Danh sách 35/36 đặc trưng ở mục 2.3.
- Ngưỡng PD cố định 5/10/20/40% và tham số PDO (600/50/20) — giữ, chỉ ghi lý do vào báo cáo.
- 6 permission và ma trận vai trò ở mục 4.2.
- 8 endpoint quản trị ở mục 4.3.
- Danh mục kiểm thử 5.2 và 7 bước CI 5.3.

---

## 1. Tổng quan lộ trình

```mermaid
flowchart LR
    P0[Phase 0<br/>Chốt tiêu chí<br/>Đóng băng môi trường] --> P1[Phase 1<br/>Vá bảo mật P0<br/>Migration nền]
    P0 --> P2[Phase 2<br/>Sửa pipeline ML<br/>Hiệu chỉnh + chia mức]
    P2 --> P3[Phase 3<br/>Multi-seed<br/>Chốt mô hình phục vụ]
    P1 --> P4[Phase 4<br/>DB mới + API quản trị<br/>Frontend Mô hình]
    P3 --> P4
    P4 --> P5[Phase 5<br/>Test, CI/CD<br/>Vận hành]
    P1 -.song song.-> P6[Phase 6<br/>Thu thập dữ liệu mới<br/>loan_outcomes]
    P5 --> P7[Phase 7<br/>Báo cáo, model card<br/>Chuẩn bị bảo vệ]
    P6 -.-> P7
```

**Nguyên tắc sắp xếp**

1. Phase 1 (bảo mật) và Phase 2 (ML) **không phụ thuộc nhau** → hai người có thể làm song song từ tuần 1.
2. Phase 4 cần **cả** Phase 1 (RBAC, migration) **và** Phase 3 (số liệu thật để hiển thị).
3. Phase 6 chạy nền, không chặn gì, nhưng **không được** đưa dữ liệu mới vào mô hình trước bảo vệ.
4. Mỗi phase có **gate**: không qua gate thì không bắt đầu phase phụ thuộc.

```mermaid
gantt
    title Lịch dự kiến (6 sprint + 1 sprint đệm; điền ngày thật theo lịch bảo vệ)
    dateFormat  YYYY-MM-DD
    axisFormat  %d/%m
    section Nền
    Phase 0 Chốt tiêu chí        :p0, 2026-11-03, 3d
    section Song song
    Phase 1 Bảo mật P0           :p1, after p0, 7d
    Phase 2 Pipeline ML          :p2, after p0, 7d
    section Mô hình
    Phase 3 Multi-seed, chốt     :p3, after p2, 7d
    section Hệ thống
    Phase 4 DB + API + FE        :p4, after p3, 10d
    Phase 5 Test CI/CD vận hành  :p5, after p4, 7d
    section Nền chạy song song
    Phase 6 Thu thập dữ liệu     :p6, after p1, 28d
    section Bảo vệ
    Phase 7 Báo cáo, model card  :p7, after p5, 7d
    Sprint đệm                   :buf, after p7, 5d
```

---

## 2. Chi tiết từng phase

### Phase 0 — Chốt tiêu chí và đóng băng môi trường (2–3 ngày)

**Mục tiêu:** mọi quyết định "đúng/sai" được ghi **trước** khi có số liệu mới; môi trường tái lập được.

| # | Việc | Đầu ra | Ưu tiên |
|---|---|---|---|
| 0.1 | Viết `docs/decision_criteria.md`: ngưỡng hiệu chỉnh (mục 5.1), chỉ số chính PR-AUC, tiêu chí phụ (Brier/ECE → KS → SHAP → tốc độ), số seed = 5, cách hiệu chỉnh đã chọn (B2), quy tắc chọn số PC (B9), số hồ sơ tối thiểu để dùng trường mới | File commit, có hash | P0 |
| 0.2 | Tag git `v-before-refactor`; `pg_dump` cơ sở dữ liệu hiện tại | Bản sao lưu + tag | P0 |
| 0.3 | Chốt Python (3.11), `pip freeze > requirements.lock`; ghi phiên bản scikit-learn / xgboost / lightgbm đã dùng để huấn luyện mô hình cũ | `requirements.lock` | P0 |
| 0.4 | `Dockerfile` + `docker-compose.yml` (api, pipeline, postgres) | Build chạy được | P1 |
| 0.5 | `docs/data_dictionary.md`: 23 cột gốc + 44→35 đặc trưng phái sinh, đơn vị NT$ 2005, giai đoạn 4–9/2005, diễn giải mã PAY_ (ghi rõ là giả định), quy tắc gộp EDUCATION/MARRIAGE **kèm lý do**, quyết định 35 dòng trùng | File commit | P0 |
| 0.6 | Tính SHA-256 của `dt.xlsx`, ghi vào `docs/data_dictionary.md` và chuẩn bị cột `dataset_hash` | Hash ghi nhận | P1 |

**Gate G0 (xong khi):** `decision_criteria.md` và `data_dictionary.md` đã commit; `requirements.lock` cài được trên máy sạch; có bản sao lưu.

---

### Phase 1 — Vá bảo mật P0 và migration nền (1 tuần, song song Phase 2)

**Mục tiêu:** đóng các lỗ hổng có thể bị khai thác ngay cả khi mô hình chưa đổi.

| # | Việc | File chính | Xong khi | Ưu tiên |
|---|---|---|---|---|
| 1.1 | Vá luồng công khai: khớp SĐT/Gmail → **trả kết quả nhưng không liên kết, không cập nhật** hồ sơ; chỉ `CUSTOMER_UPDATE` hoặc claim token hợp lệ mới ghi | `src/persistence/customers.py`, `prediction_service.py` | Test "không ghi đè" xanh | P0 |
| 1.2 | `/customers/lookup`: yêu cầu đăng nhập + permission, rate limit riêng, thông điệp giống nhau cho "không tìm thấy" và "không đủ quyền" | `customers.py` (route) | Test 401/403/429 xanh | P0 |
| 1.3 | `/results/predictions`, `/{id}`: gắn permission cho ANALYST/ADMIN; USER chỉ xem của mình; test IDOR | `results.py` | Ma trận quyền xanh | P0 |
| 1.4 | `/explain`: người thường chỉ nhận `top_reasons`; SHAP thô cần quyền | `explainability.py` | Test xanh | P0 |
| 1.5 | Ẩn chi tiết lỗi PostgreSQL (log server, trả thông điệp chung); `/health` công khai chỉ trả `ok`; CORS liệt kê origin/method/header cụ thể | `results.py`, `customers.py`, `backend/main.py` | Không còn chuỗi `Lỗi truy vấn PostgreSQL` ra ngoài | P0 |
| 1.6 | Migration `users.email` nullable (đang chờ) | `alembic/versions` | `upgrade head` + `downgrade -1` OK trên DB trống | P0 |
| 1.7 | Migration `customers`: thêm `phone_bidx`, `email_bidx`, `national_id_bidx` (HMAC-SHA256, UNIQUE); chuyển 3 cột gốc sang mã hoá, bỏ UNIQUE cũ; thêm `consent_at`. **Chuẩn hoá trước khi băm** (B7). Khoá HMAC và khoá mã hoá trong biến môi trường | `alembic/versions`, `customers.py` | UNIQUE blind index hoạt động với SĐT nhập `0912…` và `+84912…` | P0 |
| 1.8 | Tắt trường CCCD ở form và schema đầu vào cho bản bảo vệ (B8); giữ cột trong DB | `customer.py`, form | Form không còn CCCD | P0 |
| 1.9 | Giới hạn miền giá trị: `PAY_1..6 ∈ [−2, 9]`, `PAY_AMT ≥ 0`, `BILL_AMT` trong biên train, `LIMIT_BAL ≤ 1.000.000`; identity theo whitelist; `phonenumbers`, `email-validator` | `backend/api/schemas/customer.py` | Test schema từ chối giá trị sai xanh | P0 |
| 1.10 | Claim token: một lần, gắn `prediction_id`, lưu băm, hết hạn 30 phút | Module auth | Test hết hạn / dùng lại / sai người xanh | P1 |
| 1.11 | Log và `audit_logs` không chứa SĐT/Gmail/CCCD dạng rõ | Logger, audit | grep log không thấy PII | P1 |

**Gate G1:** toàn bộ test ở nhóm "Ma trận quyền", "Claim token và đăng ký", "Schema API" của mục 5.2 xanh; `alembic heads` chỉ 1 head; khôi phục từ bản sao lưu Phase 0 thành công một lần.

---

### Phase 2 — Sửa pipeline ML: đặc trưng, hiệu chỉnh, chia mức (1 tuần, song song Phase 1)

**Mục tiêu:** PD là xác suất thật; mức rủi ro phản ánh tỷ lệ vỡ nợ thật; phân khúc đặt tên theo dữ liệu.

| # | Việc | File chính | Xong khi | Ưu tiên |
|---|---|---|---|---|
| 2.1 | `config.py`: bỏ SEX/EDUCATION/MARRIAGE khỏi tập đặc trưng; thêm `AUDIT_COLS`, `FEATURE_VERSION = 2`, `RISK_BANDS`, tham số PDO, `PCA_VARIANCE_THRESHOLD` (B9) | `src/config.py` | — | P0 |
| 2.2 | `cleaning.py`: tách `AUDIT_COLS` khỏi X, trả khung kiểm tra công bằng cùng chỉ mục | `src/data/cleaning.py` | — | P0 |
| 2.3 | `preprocessing.py`: bỏ nhánh One-Hot khi không còn cột phân loại; cập nhật tên đặc trưng; median chỉ fit trên train | `src/features/preprocessing.py` | Số đặc trưng = 35 (hoặc 36 nếu giữ AGE) | P0 |
| 2.4 | `factory.py`: bỏ `class_weight='balanced'` (LR, RF); `scale_pos_weight=1` (XGB); `is_unbalance=False` (LGBM) | `src/models/factory.py` | — | P0 |
| 2.5 | **Ablation seed 42** (B1): 4 cấu hình A/B/C/D, chỉ Model 1, ghi AUC, PR-AUC, Brier, PD trung bình, % mức 4–5 vào `outputs/ablation_seed42.xlsx` | `main.py` (flag `--ablation`) | Bảng ablation có 4 dòng | P0 |
| 2.6 | Bước hiệu chỉnh sau Stage 3: theo cách đã chốt ở 0.1; lưu `calibrator.joblib` cạnh mô hình; **chỉ fit trên train** | `main.py`, `src/validation/` | `pd_calibrated` có; Brier giảm so với thô | P0 |
| 2.7 | Chọn lại ngưỡng quyết định cho F1/Recall trên tập validation (không phải 0,5 mặc định) trước khi so sánh Bảng 4 | `src/validation/` | Ngưỡng ghi trong output | P0 |
| 2.8 | Chia mức: áp `RISK_BANDS` lên `pd_calibrated`; tính bảng phân bổ 5 mức + tỷ lệ vỡ nợ thật mỗi mức; tính điểm PDO; ghi `risk_scale_version` | `src/scoring` | Đơn điệu từ mức 1→5 | P0 |
| 2.9 | Bảng hiệu chỉnh 10 dải, Brier, ECE; `group_metrics` theo SEX, nhóm tuổi, EDUCATION, MARRIAGE, phân khúc (từ khung `AUDIT_COLS`) | `src/validation/` | 3 bảng xuất ra `outputs/` | P0 |
| 2.10 | Phân khúc: bỏ tên gán cứng; mỗi lần chạy xếp hạng theo tỷ lệ vỡ nợ, sinh `label` và `risk_rank`; chọn lại số PC theo 2.1 | `segmentation`, `main.py` | `segment_profiles` có label/risk_rank; `/segments` không còn `default_rate: None` | P0 |
| 2.11 | SHA-256 cho mỗi artifact; ghi `library_versions`; truyền cho `save_run` | `main.py`, `writer.py` | Manifest sinh ra | P1 |

**Gate G2:** trên seed 42, cấu hình D đạt mọi ngưỡng bắt buộc ở 5.1 (lệch trung bình ≤ 0,02; ECE ≤ 0,03; đơn điệu; ΔAUC ≥ −0,002); số đặc trưng đúng; bảng ablation hoàn chỉnh.

---

### Phase 3 — Multi-seed, so sánh thuật toán, chốt mô hình phục vụ (1 tuần)

**Mục tiêu:** kết luận chọn thuật toán có kiểm định, không chọn theo một seed.

| # | Việc | Lệnh / đầu ra | Xong khi | Ưu tiên |
|---|---|---|---|---|
| 3.1 | Chạy 5 seed paired theo nguyên tắc Pipeline v2 | `python main.py --seed 42 7 123 2024 99 --skip-diagnostics --save-db` | 5 run trong `pipeline_runs` | P1 |
| 3.2 | Bootstrap ΔAUC và ΔPR-AUC **giữa từng cặp thuật toán** trên cùng tập test; DeLong nếu cần p-value | `src/validation/` | Bảng cặp × CI | P1 |
| 3.3 | Tuning `RandomizedSearchCV` trên train, **cùng ngân sách** cho 4 thuật toán; không chạm tập test | `main.py --tune` | Tham số ghi vào `pipeline_runs.config` | P1 |
| 3.4 | Chọn mô hình phục vụ theo `decision_criteria.md`: nếu CI chứa 0 → tương đương → tiêu chí phụ. Đặt `pipeline_runs.is_active`, `model_artifacts.is_active` | — | Một run active, có SHA-256 | P1 |
| 3.5 | Sinh `multiseed_stability.xlsx` mới; cập nhật Bảng 1–5, mô tả "44 → 35 đặc trưng", số PC, Bảng 3 phân khúc với tên mới | Báo cáo | Bảng cập nhật | P1 |
| 3.6 | Ghi quyết định H3: Model 3 không phục vụ; phân khúc dùng cho phân tích hồ sơ | Báo cáo | — | P1 |

**Gate G3:** `multiseed_stability.xlsx` có 5 seed × 4 thuật toán × 3 chiến lược; quyết định mô hình active ghi trong DB và báo cáo kèm lý do theo tiêu chí đã chốt.

---

### Phase 4 — Bảng mới, API quản trị, frontend trang "Mô hình" (1,5 tuần)

**Mục tiêu:** quản trị viên xem được độ lệch của 4 mô hình từ dữ liệu đã tính sẵn; người dùng thường chỉ thấy schema nhỏ.

| # | Việc | File chính | Xong khi | Ưu tiên |
|---|---|---|---|---|
| 4.1 | Migration: `predictions` (+`model_version`, `feature_version`, `pd_raw`, `pd_calibrated`, `risk_scale_version`, `all_model_results` JSONB, CHECK); `pipeline_runs` (+`dataset_hash`, `feature_version`, `config`, `git_commit`, `is_active`); bảng mới `model_artifacts`, `model_calibration`, `score_distribution`, `group_metrics`; `segment_profiles` (+`label`, `risk_rank`); `audit_logs` sự kiện mới | `alembic/versions`, `schema.py` | `upgrade head` / `downgrade -1` OK | P1 |
| 4.2 | `writer.py`, `queries.py`: ghi/đọc các bảng mới; nạp lại kết quả 5 seed của Phase 3 vào DB | `src/persistence/` | Dữ liệu 5 seed đầy đủ | P1 |
| 4.3 | `model_loader.py`: registry 4 thuật toán + calibrator; kiểm SHA-256 theo manifest; **kiểm `feature_version` khớp** giữa preprocessor/model/calibrator (B10); lệch → fail-fast | `backend/services/model_loader.py` | API không khởi động khi hash sai | P1 |
| 4.4 | `inference_service.py`: `predict_all_models()`, `top_reasons()`. Luồng `/predict` công khai chỉ chạy mô hình active; `all_model_results` tính **sau khi trả kết quả** (background task) hoặc chỉ khi admin gọi compare (B5) | `backend/services/` | p95 `/predict` không tăng so với trước | P1 |
| 4.5 | Tách schema `UserPredictionResult` / `AdminPredictionResult` | `backend/api/schemas/prediction.py` | USER không thấy `algorithm`, `segment`, `pd_raw` | P1 |
| 4.6 | RBAC: khai báo 6 permission (`MODEL_COMPARE_VIEW`, `MODEL_CALIBRATION_VIEW`, `MODEL_DISTRIBUTION_VIEW`, `FAIRNESS_VIEW`, `PREDICT_COMPARE_VIEW`, `MODEL_ACTIVATE`); migration seed quyền theo ma trận 4.2 | Module RBAC | Ma trận quyền mới xanh | P1 |
| 4.7 | `admin_models.py` (mới): 8 endpoint mục 4.3; mỗi lần xem ghi `audit_logs`; rate limit nhóm `/admin`; `PUT /models/active` yêu cầu SHA-256 xác nhận | `backend/api/routes/admin_models.py`, `backend/main.py` | Trả đúng dữ liệu DB | P1 |
| 4.8 | Frontend: trang "Mô hình" 4 thẻ (So sánh, Hiệu chỉnh, Phân bổ, Công bằng); thêm hàng vào ma trận trang "Vai trò"; **tiếng Việt trước** | Frontend | Hiển thị dữ liệu thật | P1 |
| 4.9 | i18n Anh/Trung cho trang Mô hình (B12) | Frontend | — | P2 |

**Gate G4:** ma trận endpoint × vai trò (ẩn danh, USER, STAFF, ANALYST, ADMIN) xanh gồm cả 8 endpoint mới; mỗi lần xem có dòng `audit_logs`; `/predict` công khai không chậm hơn trước.

---

### Phase 5 — Kiểm thử tự động, CI/CD, vận hành (1 tuần)

**Mục tiêu:** mọi thay đổi sau này đều qua cổng tự động; hệ thống chạy được ở staging với sao lưu, HTTPS, kiểm tra hash.

| # | Việc | Công cụ | Xong khi | Ưu tiên |
|---|---|---|---|---|
| 5.1 | Hoàn thiện danh mục test 5.2 (10 nhóm); thêm **test chống rò rỉ**: calibrator, median, scaler không được fit trên test | pytest, httpx | Tất cả P0/P1 xanh | P1 |
| 5.2 | CI 7 bước (lint → unit → integration + alembic → **smoke pipeline** → security → build FE + E2E → manifest). Cổng mô hình trong CI chỉ smoke (B6) | GitHub Actions | CI xanh trên PR | P1 |
| 5.3 | Nightly: pipeline đầy đủ 1 seed, áp đủ ngưỡng 5.1, lưu báo cáo artifact | GitHub Actions schedule | Chạy thành công 2 đêm liên tiếp | P1 |
| 5.4 | Triển khai staging bằng Docker Compose; HTTPS qua reverse proxy; CORS chặt; bí mật trong biến môi trường / kho bí mật | Docker, nginx/caddy | Truy cập HTTPS được | P1 |
| 5.5 | Tài khoản DB ứng dụng không DDL; tài khoản riêng cho migration | PostgreSQL | Kiểm `\du` | P1 |
| 5.6 | Sao lưu: `pg_dump` hàng ngày, giữ 14 bản; **thử khôi phục** và ghi thời gian thực tế (B14) | cron | Có biên bản khôi phục | P1 |
| 5.7 | Khởi động fail-fast: kiểm SHA-256 preprocessor, model, calibrator | `model_loader.py` | Đã làm 4.3; xác nhận ở staging | P1 |
| 5.8 | Theo dõi: PD trung bình/tuần, % mức 4–5, **PSI** trên PD và 3 đặc trưng mạnh nhất (B11), tỷ lệ 5xx, 429 | Script + dashboard đơn giản | Có số liệu 1 tuần | P1 |
| 5.9 | Quay lui: đổi `is_active` về run trước; `alembic downgrade -1`; ghi quy trình vào `docs/runbook.md` | Docs | Thử quay lui 1 lần ở staging | P1 |
| 5.10 | Hiệu năng: p95 `/predict`, `/admin/predict/compare` | locust / k6 | Số đo ghi vào báo cáo | P2 |

**Gate G5:** CI xanh; nightly xanh; biên bản khôi phục; Bảng 6 báo cáo cập nhật — mọi dòng là "Đã triển khai" hoặc "Hoãn, lý do: …".

---

### Phase 6 — Thu thập dữ liệu mới (song song, không chặn)

**Mục tiêu:** chuẩn bị dữ liệu Việt Nam có nhãn cho lần huấn luyện sau; **không** dùng trước bảo vệ.

| # | Việc | Xong khi | Ưu tiên |
|---|---|---|---|
| 6.1 | Bảng `applicant_profiles` (trường mục 1.2, có `feature_version`) và `loan_outcomes` (`prediction_id`, `outcome`, `observed_at`, `source`) | Migration OK | P2 |
| 6.2 | Form thu thập (tất cả không bắt buộc): `employment_status`, `monthly_income`, `monthly_debt_payment`, `num_active_loans`, `credit_history_months`, `employment_months`, `loan_purpose`, `housing_status`, `dependents`, `province_group` | Form lưu được | P2 |
| 6.3 | Lớp quy tắc nghiệp vụ ngoài mô hình: sinh viên → hạn mức trần thấp hơn hoặc cần người đồng bảo lãnh; AGE ≥ 18 là điều kiện đủ | Quy tắc chạy trước mô hình | P2 |
| 6.4 | Tách dữ liệu demo khỏi dữ liệu huấn luyện: chỉ hồ sơ có `loan_outcomes` mới được xuất; xuất bỏ PII; ghi `consent_at` | Script xuất | P2 |
| 6.5 | Số hồ sơ tối thiểu để dùng trường mới: ghi sẵn trong `decision_criteria.md` (Phase 0) | — | P2 |

---

### Phase 7 — Báo cáo, model card, chuẩn bị bảo vệ (1 tuần)

| # | Việc | Xong khi | Ưu tiên |
|---|---|---|---|
| 7.1 | `docs/model_card.md`: mục đích, dữ liệu, 35 đặc trưng, thuật toán active, chỉ số 5 seed, hiệu chỉnh, mức rủi ro, nhóm công bằng, hạn chế (B13) | File | P1 |
| 7.2 | `docs/data_card.md`: nguồn UCI, giai đoạn, đơn vị, quy tắc làm sạch, dòng trùng, hash | File | P1 |
| 7.3 | Báo cáo: cập nhật Bảng 1–6, bảng ablation, phần "fairness through unawareness" (B3), lý do bỏ EDUCATION (B4), lý do tham số PDO, kết luận H3 | Bản nháp hoàn chỉnh | P1 |
| 7.4 | Phần pháp lý: đối chiếu Nghị định 13/2023/NĐ-CP và Luật Bảo vệ dữ liệu cá nhân (có hiệu lực 2026) về thu thập SĐT/Gmail, đồng ý, quyền xoá; ghi rõ đã tối thiểu hoá (không thu CCCD) | Đoạn trong báo cáo | P1 |
| 7.5 | Kịch bản demo 10 phút: dự báo ẩn danh → đăng ký → lịch sử → ADMIN xem trang Mô hình → thử đổi mô hình active có SHA-256 | Kịch bản + dữ liệu mẫu | P1 |
| 7.6 | Câu hỏi dự kiến khi bảo vệ (vì sao bỏ balanced, vì sao không Segmented, vì sao PR-AUC, vì sao bỏ nhân khẩu, dữ liệu Đài Loan có đúng cho VN) + câu trả lời ngắn có số liệu | Tài liệu | P1 |

**Gate G7:** báo cáo nộp được; demo chạy trên staging; model card và data card nằm trong repo.

---

## 3. Bảng tổng hợp phụ thuộc và gate

| Phase | Phụ thuộc | Gate | Tiêu chí qua gate (tóm tắt) |
|---|---|---|---|
| 0 | — | G0 | Tiêu chí và từ điển dữ liệu đã commit; môi trường khoá; có sao lưu |
| 1 | G0 | G1 | Test quyền, không-ghi-đè, schema xanh; 1 head; khôi phục OK |
| 2 | G0 | G2 | Seed 42 đạt ngưỡng 5.1; 35/36 đặc trưng; ablation 4 dòng |
| 3 | G2 | G3 | 5 seed trong DB; mô hình active chọn theo tiêu chí |
| 4 | G1 + G3 | G4 | Ma trận quyền gồm endpoint mới xanh; audit ghi; `/predict` không chậm hơn |
| 5 | G4 | G5 | CI + nightly xanh; khôi phục thử; Bảng 6 cập nhật |
| 6 | G1 | — | Bảng và form sẵn sàng; chưa vào mô hình |
| 7 | G5 | G7 | Báo cáo, model card, demo |

---

## 4. Rủi ro và phương án

| Rủi ro | Dấu hiệu | Phương án |
|---|---|---|
| Sau khi bỏ balanced, Recall tại ngưỡng mặc định giảm mạnh, nhóm hiểu nhầm là "mô hình kém đi" | F1/Recall Bảng 4 giảm | Đã dự phòng ở 2.7: chọn lại ngưỡng trên validation; trình bày AUC/PR-AUC/KS (không đổi) là chỉ số chính |
| Isotonic quá khớp khi tập calibration nhỏ | Đường hiệu chỉnh gãy khúc, ECE test tệ hơn train | Dùng Platt cho LR; `CalibratedClassifierCV(cv=5)` cho cây |
| Mức 1 (<5%) chỉ ~3% khách → bị hỏi "chia mức có ý nghĩa không" | Mật độ mức thấp | Ghi chú ở 5.1 "mật độ mức": quần thể lệch về rủi ro thấp (vỡ nợ chung 22%); mức phản ánh rủi ro thật, không chia đều |
| Blind index trùng do không chuẩn hoá | 2 hồ sơ cùng người nhưng khác bidx | 1.7 bắt buộc chuẩn hoá; test với `0912…` và `+84912…` |
| Artifact cũ không nạp được vì lệch phiên bản thư viện | `joblib.load` lỗi | 0.3 ghi phiên bản; Phase 3 huấn luyện lại hoàn toàn trong môi trường khoá |
| Phase 4 kéo dài vì frontend | Trễ > 2 ngày | Cắt i18n (4.9) và thẻ "Công bằng" sang bảng đơn giản; ưu tiên API + test |
| Nhầm dữ liệu demo người dùng nhập vào tập huấn luyện | Số dòng train tăng bất thường | 6.4: chỉ xuất hồ sơ có `loan_outcomes`; test đếm dòng |
| Thiếu thời gian trước bảo vệ | Trễ gate G4 | Thứ tự cắt giảm: 5.10 → 4.9 → 6.x → 5.8 (PSI) → thẻ Công bằng (giữ dữ liệu trong DB, bỏ giao diện) |

---

## 5. Danh sách file mới sẽ xuất hiện trong repo

```
docs/
  decision_criteria.md      # Phase 0 — tiêu chí chốt trước
  data_dictionary.md        # Phase 0
  model_card.md             # Phase 7
  data_card.md              # Phase 7
  runbook.md                # Phase 5 — triển khai, sao lưu, quay lui
  api_admin.md              # Phase 4 — 8 endpoint quản trị
requirements.lock           # Phase 0
Dockerfile, docker-compose.yml
.env.example
.github/workflows/ci.yml, nightly.yml
backend/api/routes/admin_models.py
alembic/versions/*_users_email_nullable.py
alembic/versions/*_customers_blind_index.py
alembic/versions/*_model_tables.py
alembic/versions/*_rbac_model_permissions.py
alembic/versions/*_applicant_profiles_loan_outcomes.py
outputs/ablation_seed42.xlsx
outputs/multiseed_stability.xlsx
models/manifest.sha256
```
