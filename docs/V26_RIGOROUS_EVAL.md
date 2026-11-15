# V26 — Đánh giá chặt (`scripts/rigorous_evaluation.py`)

Repeated stratified CV 3×5 = 15 fold trên toàn bộ 30.000 hồ sơ UCI; tiền xử lý và PCA fit TRONG từng fold. Thuật toán: Logistic, HistGB (script tự thêm XGBoost nếu đã cài — hãy chạy lại trên máy có XGBoost rồi cập nhật bảng). Kết quả đầy đủ: `outputs/rigorous/results.{json,csv}`.

## 1. PCA 90% so với không PCA (kiểm định thống kê)
| Thuật toán | AUC không PCA | AUC PCA 90% | Chênh | KTC 95% | p (Nadeau-Bengio) | p (Wilcoxon) | PCA thắng |
|---|---|---|---|---|---|---|---|
| Logistic | 0.757 | 0.735 | −0.023 | [−0.024, −0.022] | < 0.001 | 0.0001 | 0/15 fold |
| HistGB | 0.787 | 0.770 | −0.017 | [−0.018, −0.016] | < 0.001 | 0.0001 | 0/15 fold |
PCA kém hơn có ý nghĩa thống kê, kể cả khi dùng kiểm định t hiệu chỉnh cho tương quan giữa các fold.

## 2. Giá trị nghiệp vụ (chi phí quyết định)
Chi phí = (tỷ lệ chi phí) × số người vỡ nợ bị bỏ sót + số người tốt bị từ chối nhầm, chia cho số khách. Tỷ lệ FN:FP là **giả định**, không đo từ dữ liệu.
| Tỷ lệ FN:FP | Chi phí/khách HistGB | Duyệt tất cả | Từ chối tất cả | Recall | Tỷ lệ bị từ chối |
|---|---|---|---|---|---|
| 3:1 | 0.395 | 0.664 | 0.779 | 59% | 25% |
| 5:1 | 0.541 | 1.106 | 0.779 | 81% | 51% |
Model giảm chi phí 40% (3:1) và 31% (5:1) so với chiến lược đơn giản tốt nhất. Ngưỡng tối ưu (≈ 0.26 và 0.15) thấp hơn nhiều so với 0.5 mặc định. PCA cho chi phí cao hơn (0.407 và 0.559).

## 3. Hiệu chỉnh xác suất
Mô hình không điều chỉnh: ECE ≈ 0.007, PD trung bình 22.1% đúng bằng tỷ lệ vỡ nợ quan sát (22.1%) — tốt trên chính UCI.
Sau điều chỉnh mặt bằng V19 (hệ số odds 0.425): PD trung bình 12.5%, ECE tăng lên ≈ 0.096 **trên UCI**. Đây là hệ quả có chủ đích (kéo PD về mặt bằng giả định thấp hơn), nhưng có nghĩa là PD đã điều chỉnh **không thể kiểm chứng bằng dữ liệu UCI**; chỉ kiểm chứng được khi có tỷ lệ vỡ nợ thật của danh mục. Trong báo cáo nên trình bày như hiệu chỉnh giả định.

## 4. Phân tích lỗi (HistGB không PCA, ngưỡng chi phí 5:1)
| Nhóm PAY_1 (trễ hạn kỳ gần nhất) | n | Vỡ nợ thực | PD trung bình | AUC trong nhóm | Bỏ sót | Từ chối nhầm |
|---|---|---|---|---|---|---|
| −1 (trả đủ) | 8.445 | 15.6% | 15.2% | 0.69 | 34% | 38% |
| 0 (trả tối thiểu) | 14.737 | 12.8% | 13.3% | 0.69 | 42% | 32% |
| 1 | 3.688 | 33.9% | 33.9% | 0.68 | 2% | 91% |
| 2 | 2.667 | 69.1% | 67.9% | 0.60 | 0% | 100% |
| 3+ | 463 | 71.9% | 69.7% | 0.67 | 0% | 100% |
- PD khớp tỷ lệ thực ở mọi nhóm (hiệu chỉnh tốt).
- Khó nhất là nhóm trả đúng hạn hoặc trả tối thiểu (chiếm 77% khách): khả năng phân biệt chỉ ≈ 0.69, và ngưỡng 5:1 bỏ sót 34–42% người vỡ nợ ở đó. Từ trễ hạn 2 kỳ trở lên model duyệt hầu như không ai (đúng nghiệp vụ nhưng từ chối nhầm 100% người trả được).
