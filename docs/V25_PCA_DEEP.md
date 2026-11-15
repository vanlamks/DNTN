# V25 — PCA đi sâu (script `scripts/pca_deep_experiment.py`)

Dữ liệu UCI, 44 đặc trưng sau tiền xử lý, 3 seed (42, 7, 123), PCA/PLS chỉ fit trên train. Thuật toán: Logistic và HistGradientBoosting (script tự thêm XGBoost nếu đã cài — hãy chạy lại trên máy có XGBoost và cập nhật số liệu). Kết quả đầy đủ: `outputs/pca_deep/results.{json,csv}` và 2 biểu đồ `.png`.

## Kết quả (AUC trung bình, chênh lệch so với không PCA)
| Phương án | Logistic | HistGB |
|---|---|---|
| Không PCA (44 chiều) | 0.759 | 0.789 |
| A. PCA 17 thành phần | 0.734 (−0.025) | 0.772 (−0.017) |
| A. PCA 25 thành phần | 0.755 (−0.004) | 0.774 (−0.015) |
| A. PCA 35–40 thành phần | 0.759 (≈ 0) | 0.776 (−0.013) |
| B. PCA chỉ khối hóa đơn (39 chiều) | 0.759 (+0.0003) | 0.789 (−0.0002) |
| C. Gốc + 5 điểm PCA | 0.759 (0.000) | 0.790 (+0.0003) |
| D. PLS 17 thành phần (có giám sát) | 0.757 (−0.002) | 0.776 (−0.014) |

## Kết luận đo được
1. AUC tăng đều theo số thành phần và không vượt không-PCA ở bất kỳ k nào; với Logistic, k ≥ 35 chỉ ngang bằng.
2. Nén riêng khối hóa đơn (nơi đa cộng tuyến nằm) không mất gì (chênh ±0.0003, nằm trong nhiễu) nhưng cũng không tăng: đa cộng tuyến không phải điểm nghẽn của các thuật toán này.
3. Thêm điểm PCA vào đặc trưng gốc không thêm thông tin dự báo (chênh ≤ 0.0003).
4. PLS có giám sát giữ tốt hơn PCA cùng số chiều với Logistic (17 chiều: 0.757 so với 0.734), cho thấy phần mất của PCA đến từ việc nó chọn hướng theo phương sai, không theo nhãn. Với cây tăng cường cả hai đều thua không giảm chiều.
5. Phương sai không đồng nghĩa sức dự báo, nhưng cũng không hoàn toàn độc lập: tương quan giữa phương sai và sức dự báo đơn biến của thành phần khoảng 0.49. PC2 (13.7% phương sai: hạn mức, trễ hạn, hóa đơn) có AUC đơn biến cao nhất (0.70); PC1 (29.6%, các tỷ lệ sử dụng tín dụng) 0.61; PC10 chỉ chiếm 2.7% phương sai nhưng AUC đơn biến 0.58, cao hơn PC3–PC9 (0.52–0.58), vì vậy cắt các thành phần phương sai nhỏ làm mất tín hiệu.
6. Thành phần chính ổn định: độ tương đồng không gian con 17 chiều giữa các seed là 0.94–0.997.
7. Ý nghĩa của các thành phần: PC1 ≈ mức sử dụng tín dụng; PC2 ≈ quy mô hạn mức/hóa đơn đối lập với số tháng trễ; PC3 ≈ hạn mức và trễ hạn đối lập mức sử dụng; PC4 ≈ xu hướng số tiền trả và hóa đơn.

## Cách trình bày
PCA giữ được cấu trúc và nén được dữ liệu mà không mất gì khi chỉ nén khối hóa đơn, nhưng không tăng độ chính xác dự báo; giá trị của PCA nằm ở phân khúc, giải thích và giảm chiều. Chưa kiểm chứng ngoài UCI.
