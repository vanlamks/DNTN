# V6 – Mở rộng đầu vào và quản trị (bản phát triển, chưa kiểm thử staging)

## Thực hiện

- Form có các trường tự khai: nghề nghiệp, tình trạng việc làm, thu nhập, doanh thu, nghĩa vụ trả nợ hằng tháng, thâm niên, khoản vay đang hoạt động, điểm tín dụng gần nhất và ngày ghi nhận, quê quán, năm sinh. Có **checkbox đồng ý** trước khi gửi. Dữ liệu lưu ở `predictions.applicant_context`, KHÔNG đưa vào mô hình UCI đã huấn luyện.
- Migration mới `0018_context` nối từ `0017_v4_monitor` để thêm cột JSON `predictions.applicant_context`; tuyệt đối không dùng `stamp` thay cho `upgrade`.
- Giữ lựa chọn đơn vị VND/USD/EUR/NTD. `CurrencyAmountInput` quy đổi về NT$ khi gửi mô hình dùng đơn vị UCI; các tỷ giá hard-code chỉ **minh hoạ**, không dùng cho nghiệp vụ tín dụng thực tế. Cần bổ sung nguồn tỷ giá được cấp phép, dấu thời gian, lịch sử FX và kiểm thử trước production.
- Nút sao chép số dư dư nợ giữa các kỳ, chỉ khi người dùng **chủ động nhấn**; không tự suy số tiền trả nợ do thiếu giao dịch mới, lãi, phí. Tự động điền có thể làm sai số, nên yêu cầu xác nhận hồ sơ.
- `GET /api/v1/operations/portfolio`: quyền `MODEL_COMPARE_VIEW` (ANALYST/ADMIN), đếm lượt dự đoán website và phân loại mức rủi ro/phân khúc; ẩn ô thống kê dưới 5 hồ sơ. Đây **không phải tỷ lệ vỡ nợ thực tế**.
- `GET /api/v1/operations/audit`: chỉ ADMIN, giới hạn số dòng; không trả nội dung request, định danh khách hàng hay địa chỉ IP; ghi dấu sự kiện xem.
- `GET /api/v1/my-predictions/{id}/reasons`: người dùng đã đăng nhập chỉ xem được dự đoán do mình tạo/nhận, trả 3 hướng tác động SHAP dạng ngôn ngữ thường, không trả SHAP thô. Trường hợp mô hình cũ và dữ liệu cũ không giải thích được, API trả 503.
- Sửa `PredictionResult.claim_token` thiếu trong V5 (trước đây có thể gây lỗi khi tạo claim token).
- Bỏ mô tả phân khúc mã cứng bị đảo ngược; đọc nhãn từ `segment_profiles` nếu có, hoặc ghi rõ chưa đủ dữ liệu. Mô hình V4 baseline hiện xuất `segment = -1` (chưa phân cụm), không giả vờ đã chạy PCA/K-Means ở suy luận.

## Điều **chưa** hoàn thành; không được tuyên bố đã học

- Dataset UCI 2005 không chứa nhãn thực theo nghề nghiệp/doanh thu/điểm tín dụng ngoài hệ thống hoặc Việt Nam hiện nay. SHAP giải thích *mô hình đã học*, **không thể học thay dữ liệu** hoặc đặt tùy ý tỷ trọng cho các biến. Không thể bảo đảm gần nhất phải quan trọng nhất, hay nhân khẩu <5% bằng cách thay các nhãn trên giao diện. Họ tên, quê quán không nên đưa vào điểm tín dụng.
- Quy trình đúng: nguồn dữ liệu mới có đồng ý → thu nhãn mặc định thật theo thời gian → tách train/validation/test theo thời gian và theo khách hàng → thử đặc trưng trễ hạn theo thời gian, điểm tín dụng gần nhất, thu nhập/DTI → hiệu chỉnh PD → SHAP/permutation importance, kiểm toán fairness → chốt mô hình bằng PR-AUC, Brier, ECE và kiểm thử drift. Nên đặt giới hạn *đo lường* nhân khẩu học trước train thay vì làm sai SHAP hậu nghiệm.
- Chưa có xác thực thu nhập, CIC, dữ liệu Việt Nam được gắn nhãn, cập nhật tỷ giá thật, hành vi consent rút lại hoặc chính sách lưu trữ dữ liệu hoàn chỉnh.
- Chưa chạy migration PostgreSQL trực tiếp tại máy người dùng. Trong môi trường build này npm không tải đủ dependencies để chạy Vite, nên frontend build **chưa được xác nhận**.

## Windows 11 / PostgreSQL 17 – triển khai V6 lên bản V5 đã có migration 17

1. Sao lưu DB trước. Ví dụ chạy PowerShell nếu `pg_dump` có trên PATH: `pg_dump -h localhost -U postgres -d credit_risk_v5 -Fc -f D:\\DNTN\\credit_backup_v5.dump`.
2. Giải nén V6 sang **thư mục mới**, giữ riêng bản V5 cũ. Sao chép `.env` cũ sang V6 bằng tay (KHÔNG đóng gói `.env` trong ZIP). Dùng môi trường ảo Python 3.13 của V6, cài theo `requirements.txt`, `requirements-boosting.txt` (không mang `.venv` từ ZIP).
3. `python -m alembic current` phải là `0017_v4_monitor` khi trỏ vào DB cũ. `python -m alembic heads` phải là `0018_context`. Chạy `python -m alembic upgrade head`. Sau đó `python -m alembic current` phải là `0018_context`.
4. SQL pgAdmin: `SELECT version_num FROM alembic_version;` và `SELECT column_name FROM information_schema.columns WHERE table_name='predictions' AND column_name='applicant_context';`.
5. `python -m scripts.seed_rbac` (nếu trước đó đã seed, script phải được kiểm tra tránh nhân bản) và `python -m pytest -q tests/test_v6_context.py tests/test_integration.py tests/test_v4.py`.
6. Frontend: `cd frontend; npm ci; npm run build; npm run dev`. Backend: ở thư mục gốc `python -m uvicorn backend.main:app --port 8000`.
7. Đăng nhập ANALYST xem `/operations`, ADMIN xem `/audit`, USER tạo dự đoán rồi nhấn nút xem lý do sau khi lưu; kiểm tra có `saved: true`. Dashboard `/models` là kết quả test offline, `/operations` là thống kê vận hành từ PostgreSQL, không trộn hai nguồn.

## Security

Thông tin nhập là tự khai và dễ bị làm giả. Không dùng để ra quyết định cấp tín dụng tự động. Không được lưu dữ liệu nhạy cảm vào audit log hay trình duyệt lâu dài. Chỉ dùng trên staging và cần kiểm tra bảo mật/luật bảo vệ dữ liệu cá nhân trước khi triển khai thực tế.
