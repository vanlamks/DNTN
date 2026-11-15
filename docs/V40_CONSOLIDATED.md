# V40: bản tổng hợp V32 đến V39

Bản này gộp toàn bộ thay đổi từ V32 đến V39 vào một project đầy đủ (không cần áp từng gói tệp thay đổi).

## Thay đổi theo phiên bản

| Phiên bản | Nội dung | Tệp chính |
|---|---|---|
| V32 | Xếp khách mới vào phân khúc khi dự đoán (chỉ STAFF, ANALYST, ADMIN thấy); bộ xếp nhóm kèm mã băm SHA-256; bộ lọc ngày cho trang tổng quan | `src/clustering/serving.py`, `scripts/train_segmenter.py`, `models/v4/segmenter.*`, `backend/services/inference_service.py`, `backend/api/routes/operations.py` |
| V33 | Kịch bản dự báo: `POST /api/v1/scenario` (công khai như `/predict`, giới hạn 30 lần/60 giây, không ghi CSDL) và trang Kịch bản dự báo | `src/scenario/scenarios.py`, `backend/api/routes/scenario.py`, `frontend/src/pages/Scenario.jsx` |
| V34 | Hoàn thiện trang Kịch bản, chuỗi đa ngôn ngữ | `Scenario.jsx`, `i18n/translations.js` |
| V35 | Hệ thống thiết kế giao diện: màu, phông Be Vietnam Pro, thanh bên có biểu tượng | `index.css`, `DashboardLayout.jsx` |
| V36 | Thiết kế lại trang Dự báo (thẻ kết quả), tổng quan có chọn khoảng thời gian và so sánh kỳ trước, cửa sổ chi tiết lịch sử (modal) | `Modal.jsx`, `PredictionResult.jsx`, `History.jsx`, `Dashboard.jsx`, `routes/operations.py` |
| V37 | Trang đăng nhập và đăng ký mới, menu theo nhóm | `Account.jsx`, `DashboardLayout.jsx` |
| V38 | Thanh bên tự thu gọn ở trang đăng nhập, có nút kéo ra | `DashboardLayout.jsx`, `index.css` |
| V39 | Hình PCA minh hoạ dạng SVG nền sáng cho khung đăng nhập | `Account.jsx` |

Không có migration cơ sở dữ liệu mới trong V32 đến V39.

## Đã kiểm tra trong môi trường rút gọn

- `pytest`: 83 ca đạt. Năm tệp (`test_integration`, `test_v10_rbac`, `test_v4`, `test_v6_context`, `test_v8_features`) chưa chạy được vì môi trường kiểm tra thiếu `fastapi` và `xgboost`; hãy chạy lại trên máy đã cài đủ thư viện.
- Cú pháp toàn bộ mã `frontend/src` được kiểm tra bằng esbuild (không lỗi). Chưa chạy `npm run build` và chưa chạy giao diện với backend thật.

## Cần chạy trên máy trước khi nộp

1. `pip install -r requirements.txt -r requirements-boosting.txt`, `alembic upgrade head`, `python -m scripts.seed_rbac`.
2. `python -m pytest tests -q` (kỳ vọng toàn bộ đạt khi đủ thư viện).
3. Chạy backend và frontend; thử: dự báo (STAFF thấy phân khúc, USER không thấy), trang Kịch bản, trang Tổng quan với bộ lọc ngày, lịch sử có cửa sổ chi tiết, đăng nhập với thanh bên thu gọn.
4. Chụp ảnh giao diện và kết quả để chèn vào báo cáo.

## Quyết định về phạm vi

- Mô hình 1 và phân khúc PCA + K-Means là phần cốt lõi. Mô hình 2 là phần mở rộng: chỉ tính khi người dùng nhập thêm thông tin bổ sung (có thu nhập); không nhập thì PD cuối bằng PD của mô hình 1. Đặt `MODEL2_WEIGHT=0` để tắt hẳn.
- Hệ số điều chỉnh mặt bằng PD (`PD_ODDS_FACTOR`): mặc định trong `src/config.py` vẫn là 0,425 (đặt theo yêu cầu, không học từ dữ liệu thật). Báo cáo không đưa ra hệ số này; muốn PD trên web khớp với số liệu trong báo cáo, đặt `PD_ODDS_FACTOR=1` trong `.env`.
- CI GitHub và tăng cứng bảo mật (OTP, quản lý bí mật) để làm sau cùng.

## Tài liệu kèm theo

`docs/bao_cao.docx` (báo cáo đồ án theo hướng dẫn của Khoa), `docs/bao_cao_tien_do.docx` (báo cáo tiến độ).

## Bổ sung sau V40

- `PD_ODDS_FACTOR` mặc định đổi từ 0,425 lên 0,5 (`src/config.py`); vẫn là giá trị đặt theo yêu cầu, không học từ dữ liệu thật; đặt 1 để tắt.
- `scripts/pca_prediction_experiment.py` thêm Random Forest và mạng nơ-ron (và tự thêm XGBoost, LightGBM khi đã cài). Kết quả: `outputs/pca_prediction/`.
- `scripts/gmm_vs_kmeans.py` (mới): so sánh K-Means và GMM ở k = 4. Kết quả: `outputs/segmentation/gmm_vs_kmeans.json`.

## V41: chuẩn hóa ngưỡng chi trả và đặc trưng mô hình 2
- Ngưỡng chi trả (`backend/services/affordability.py`): nhà 28%, nợ 36%, tổng nhà + xe + nợ 43%, xe 15% (nội bộ), thu nhập còn lại mỗi người tối thiểu 2.000.000 VND. Thay cho bộ 20/15/35/35/30% cũ. Chỉ là chuẩn tham khảo, không phải quy định của Ngân hàng Nhà nước.
- Mô hình 2: thêm 5 đặc trưng phát sinh (`DERIVED_FEATURES`), không dùng tuổi, không dùng thu nhập/nợ hộ gia đình. `scripts/train_model2.py` so sánh 8/11/16 biến và chỉ giữ 16 biến nếu AUC trung bình cao hơn. Đã chạy trên 307.511 dòng: AUC trung bình 3 seed 0,5536 (8 biến), 0,6141 (11 biến), 0,6141 (16 biến) -> đặc trưng phát sinh không giúp, giữ 11 biến.
- Tình trạng hôn nhân của mô hình 1 chưa nối vào mô hình 2.
- V41b: trang Phân khúc có biểu đồ diễn biến 6 tháng và bảng tiêu chí phân chia 4 cụm (`timeline` trong pca_vs_raw.json, do build_segmentation_report.py tạo). Nếu đã lưu báo cáo cũ vào PostgreSQL thì chạy lại build_segmentation_report.py --save-db.
