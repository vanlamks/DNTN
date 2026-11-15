# Model card (bản nháp)
- Bài toán: dự đoán DEFAULT trong kỳ tiếp theo từ lịch sử thẻ tín dụng, phục vụ nghiên cứu không thay thế quyết định tín dụng thực.
- Cấu trúc: StandardScaler / PCA / K-Means để phân tích phân khúc; mô hình Baseline cho scoring.
- Model artifacts hiện có là phiên bản cũ, có thể được train với class weighting; PD chưa được chứng minh calibration.
- Các cải tiến bắt buộc trước khi công bố: loại SEX/EDUCATION/MARRIAGE khỏi dữ liệu chấm điểm, retrain, 5 seed paired, Brier, ECE, fairness metrics, artifact SHA-256.
- Không được ghi số liệu hiệu năng mới nếu không có log thực nghiệm.
