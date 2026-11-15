# Data card (bản nháp)
- Dữ liệu cũ: `data/raw/dt.xlsx`, bộ thẻ tín dụng UCI Đài Loan (năm 2005, NT$), không phản ánh trực tiếp người vay Việt Nam hiện nay.
- Dữ liệu mới người dùng tải: `dataset_credit_v2(1).xlsx`, chứa sheet `data`, `data_dictionary`, `cleaning_log`, `new_fields_template`.
- Dataset V2 có 30.000 dòng dữ liệu (30.001 dòng gồm header), 26 cột: `ID`, 20 biến tài chính, 4 cột audit, `IS_DUPLICATE`, `DEFAULT`. Các cột đầu vào không trùng schema train hiện tại: phải ánh xạ `AUDIT_*` ra khung công bằng riêng và không trộn vào chấm điểm. Hai tệp SHA-256 khác nhau; chưa thay thế dữ liệu huấn luyện cũ khi chưa chạy lại pipeline.
- Dữ liệu nhập web demo không được bổ sung vào training khi chưa có loan outcome đã xác minh.
- Không thu CCCD cho mục đích demo; phải có sự đồng ý hợp lệ khi lưu định danh thật.
