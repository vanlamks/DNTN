# Bản cập nhật: nhập tiền theo đơn vị của bạn, tự tính thừa/thiếu nợ, SHAP phân hoá + what-if

## 1. Nhập tiền (frontend)
- Ô tiền nhập theo đơn vị bạn chọn (mặc định VNĐ, được nhớ lại). Ngay dưới mỗi ô hiện **số NT$ tương ứng, chính xác theo tỷ giá** (không làm tròn về số tròn NT$).
- Lỗi cũ: mỗi lần gõ, ô bị tính lại từ NT$ đã làm tròn 2 số lẻ nên số bạn gõ bị nhảy (vd. 1.000.000 VNĐ thành 999.999,4). Nay ô giữ đúng chuỗi bạn gõ; chỉ đồng bộ lại khi giá trị đổi từ bên ngoài (tự điền, tải hồ sơ cũ) hoặc đổi đơn vị.
- Thông báo ngoài khoảng cho phép hiện theo đơn vị đang dùng kèm NT$.
- File: `utils/exchangeRates.js`, `components/CurrencyAmountInput.jsx`, `components/CustomerForm.jsx`, `pages/RiskPrediction.jsx`.

## 2. Tự tính tiền thừa / thiếu nợ (frontend)
- `utils/repayment.js` + `components/RepaymentBalance.jsx`: mỗi kỳ tính `còn lại = dư nợ đầu kỳ (BILL_AMT kỳ trước) − đã trả (PAY_AMT)`; dương = **thiếu**, âm = **thừa**; thêm "phát sinh trong kỳ" và tổng cuối bảng.
- Tự điền "đã trả": trạng thái −1 (trả đủ) → bằng dư nợ kỳ trước; −2 (không phát sinh) → 0 và khoá ô. Ô bạn đã tự sửa thì không bị ghi đè.
- Cảnh báo mềm (không chặn dự báo) khi trạng thái và số tiền mâu thuẫn, hoặc dư nợ vượt hạn mức.
- Kỳ 6 không tính được vì thiếu BILL_AMT7 (giới hạn của bộ dữ liệu UCI).

## 3. SHAP phân hoá mạnh hơn + counterfactual (backend + frontend)
- `src/explainability/factor_analysis.py`: gộp SHAP theo **nhóm yếu tố** (trễ hạn, mức dùng hạn mức, mức trả nợ, dư nợ, hạn mức) vì nhiều đặc trưng cùng một tín hiệu nên SHAP bị chẻ nhỏ; thêm `share`, `key` (nhóm chủ chốt), `emphasis` (độ tương phản, luỹ thừa 1,5), phân vị của khách trong dữ liệu và `relative_impact` (|SHAP| gấp mấy lần mức điển hình).
- `src/explainability/counterfactual.py`: what-if — đổi từng đòn bẩy sang mức **lấy từ dữ liệu** (tỷ lệ vỡ nợ theo trạng thái PAY, phân vị của nhóm khách không vỡ nợ), tính lại PD bằng đúng pipeline suy luận, xếp theo mức giảm PD; có lộ trình từng bước và kịch bản xấu đi.
- `models/v4/explain_reference.json` dựng từ `data/raw/dt.xlsx` bằng `scripts/build_explain_reference.py` (đã ghi SHA-256 vào `models/v4/manifest.json`; backend kiểm khi khởi động).
- `backend/services/explain_service.py` điều phối; `POST /api/v1/explain` trả thêm `groups`, `features`, `what_if`, `pd_percentile`, `notes` (trường cũ giữ nguyên). Thiếu file tham chiếu thì tự quay về SHAP cơ bản.
- Trang Giải thích: `ExplainGroups`, `ExplainEvidence`, `WhatIfPanel` (vi/en/zh).

## Cách áp dụng
1. Chép các file trong gói này đè vào project (giữ nguyên đường dẫn). `models/v4/manifest.json` đã có thêm 1 dòng SHA-256 cho `explain_reference.json`.
2. Nếu đổi dữ liệu hoặc feature_version: `python scripts/build_explain_reference.py --update-manifest`.
3. Cần `V4_ACTIVE=1` và đã cài `xgboost`, `shap` (như requirements hiện có) để backend nạp model và giải thích.
4. `pytest tests/test_v11_explain.py -q` (không cần xgboost/shap).

## Giới hạn cần biết
- Bản kiểm thử ở đây dùng model và SHAP thay thế (máy không cài được xgboost/shap): đã kiểm đường dẫn dữ liệu, hình dạng kết quả và logic; **chưa chạy với XGBoost + SHAP thật của bạn**. Hãy gọi thử `/api/v1/explain` một lần sau khi khởi động.
- Phân vị và "gấp mấy lần điển hình" là so với dữ liệu UCI 2005 (Đài Loan), không phải dân số Việt Nam. What-if là độ nhạy của model, không phải lời khuyên tín dụng hay quan hệ nhân quả.
- `/explain` vẫn yêu cầu quyền `MODEL_COMPARE_VIEW` như trước.
