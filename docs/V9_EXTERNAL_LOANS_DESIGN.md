# V9 — nợ từ ngân hàng và các bên cho vay khác

## Phạm vi đã thực hiện

- Trong form thu thập bổ sung, nhập tối đa 20 khoản vay, mỗi khoản có loại bên cho vay, tên tùy chọn, số tiền vay ban đầu, dư nợ, lãi suất năm (%), thời hạn, số tháng đã vay (có thể vượt kỳ hạn nếu quá hạn), nghĩa vụ trả mỗi tháng, số ngày quá hạn, số kỳ trễ trong 6 tháng, tình trạng đúng hạn và mức đối chiếu chứng từ.
- Phân nhóm: BANK, FINANCE_COMPANY, OTHER_LENDER. Không đồng nhất “tín dụng” với một loại duy nhất.
- Tất cả số tiền được phép nhập VND/USD/EUR/NTD; quy đổi NT$ bằng tỷ giá tham chiếu 2026-11-08 đã chốt tại V8; chưa phản ánh tương đương sức mua với dữ liệu Đài Loan 2005.
- Hiển thị tổng dư nợ, tổng nghĩa vụ tháng nếu đủ dữ liệu, DTI tham khảo, số khoản quá hạn, cờ có nợ ở nhiều loại bên cho vay. Lưu dữ liệu bổ sung trong `predictions.applicant_context` JSON đã có từ revision `0018_context`. **Không cần migration mới**.
- Backend có hàm `summarize_external_debts()` phục vụ phát triển API quản trị sau này. Chưa kết nối những chỉ số này vào dashboard quản trị hoặc phản hồi PD.

## Lưu ý về mô hình và tính khoa học

**KHÔNG** cộng thêm một hệ số tùy ý vào xác suất vỡ nợ khi nợ công ty tài chính, khi dư nợ tăng hoặc khi đồng thời có hai khoản vay. UCI không có nhãn/biến nợ ngoại bảng, không thể huấn luyện hệ số khách quan từ tập hiện tại. Với cùng dữ liệu lịch sử thẻ, PD **vẫn do model active V8** quyết định; các chỉ số mới chỉ phục vụ phân tích khoản phải trả, chưa phải xác suất vỡ nợ hay SHAP cho mô hình.

Để chứng minh tác động, thu thập dataset nhiều khoản vay có nhãn kết quả trả nợ, lưu ngày chốt đặc trưng trước thời gian xảy ra nhãn; đánh giá thêm `total_external_outstanding`, `external_monthly_payment`, `external_dti`, `active_lender_count`, `multiple_lender_types`, `bank_overdue_count`, `nonbank_overdue_count`, `max_days_past_due`, `months_remaining`, `verified_debt_fraction`. Không dùng tên/số điện thoại/quê quán làm predictor. Kiểm tra độ đúng, bias và độ ổn định 5 seed + calibration; SHAP chỉ sau khi train thật trên dữ liệu này. So sánh **ngân hàng** với **tổ chức phi ngân hàng** trên số liệu quan sát được, không mặc định loại nào luôn rủi ro hơn.

### Bảo vệ dữ liệu

Chỉ thu khi người dùng tích đồng ý lưu thông tin bổ sung. Không thu số tài khoản, giấy tờ, mã OTP. `evidence_status` do khách tự chọn **không phải bằng chứng đã xác minh bởi nhân viên**; trong triển khai thật phải có luồng xác nhận riêng có audit và role rõ. Không để USER xem dữ liệu nợ của người khác.

## Chạy

- Backend: `python -m pytest tests/test_v9_external_loans.py -q`
- Frontend: `cd frontend; npm ci; npm run build`
- DB đã ở `0018_context`: không chạy thêm migration nào; kiểm `python -m alembic current`.
