# V21 — PCA ở bước dự báo (kết quả đo thật)

Script: `scripts/pca_prediction_experiment.py` -> `outputs/pca_prediction/results.{json,csv}`; API `GET /api/v1/segments/pca-prediction`; hiển thị ở trang Phân khúc.

Thiết lập: UCI Taiwan, 44 đặc trưng sau tiền xử lý, PCA fit chỉ trên train, 5 seed (42, 7, 123, 2024, 99), cùng split. Chưa có XGBoost trong môi trường chạy; dùng HistGradientBoosting (cây tăng cường, cùng họ) và Logistic. Script tự thêm XGBoost nếu đã cài.

| Thuật toán | Không PCA | PCA 90% (17 chiều) | PCA 99% (30 chiều) |
|---|---|---|---|
| Logistic, AUC | 0.759 | 0.736 | 0.758 |
| HistGB, AUC | 0.788 | 0.771 | 0.773 |

- PCA 90% **không** thắng không-PCA ở seed nào (0/5, cả hai thuật toán); AUC giảm trung bình 0.023 (Logistic) và 0.017 (HistGB). Khoảng tin cậy bootstrap của chênh lệch AUC không chứa 0 ở mọi seed.
- Với ngưỡng 99% (30 chiều) Logistic gần bằng không-PCA nhưng vẫn không hơn.
- PCA giúp **giảm chiều** (44 -> 17) và rút ngắn thời gian huấn luyện cây (~35%), đổi lại mất 1.7–2.4 điểm AUC. Không cải thiện độ chính xác dự báo.
- Hệ quả cho đề tài: giá trị của PCA nằm ở **phân khúc/giải thích cấu trúc dữ liệu** và giảm chiều, không phải tăng AUC. Vì thế model dự báo phục vụ (v4) dùng đặc trưng gốc.
