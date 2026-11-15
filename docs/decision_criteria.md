# Tiêu chí đánh giá — phiên bản dự kiến, chưa chốt bằng commit trước thực nghiệm
- Chỉ số chính: PR-AUC (sau đó AUC-ROC và KS).
- Năm seed: 42, 7, 123, 2024, 99; chia tập stratified độc lập theo từng seed, so sánh paired trên cùng test mỗi seed.
- Calibration trên train/validation, tuyệt đối không dùng test để fit: Logistic Regression dùng Platt; cây dùng isotonic nếu đủ mẫu.
- Kiểm tra: |mean(PD)-event rate| <= 0.02, ECE<=0.03, Brier giảm, các mức risk có observed rate tăng dần.
- PCA: >=90% phương sai train; số thành phần phải học lại sau khi bỏ nhân khẩu.
- Risk bands: 5%, 10%, 20%, 40% áp trên PD **đã hiệu chỉnh**.
- Các ngưỡng trên là đề xuất trong tài liệu 24/10; không tuyên bố đã được kiểm chứng.
