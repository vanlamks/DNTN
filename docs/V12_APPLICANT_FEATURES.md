# V12 — Thu nhập, nhà ở, hộ gia đình và cách nâng độ chính xác

## Vấn đề cần nói thẳng

Thu nhập, nhà thuê/sở hữu, tiền thuê, thu nhập gia đình **rất liên quan** đến khả năng trả nợ, nhưng **bộ UCI không có** các biến này. Model đang phục vụ chỉ học từ 23 cột thẻ, nên:

- **Không thể** "thêm biến vào model" bằng dữ liệu UCI. Mọi hệ số gán tay (ví dụ "thuê nhà +3% PD") là bịa số, không có nhãn nào chứng minh.
- **Không nên** hứa AUC tăng. AUC ~0,77–0,78 trên UCI gần trần của bộ dữ liệu; chỉnh thuật toán chỉ nhích vài phần nghìn.
- Cách **thật** để chính xác hơn là thu dữ liệu thật có nhãn vỡ nợ chứa các biến này, rồi **đo** xem chúng có giúp không.

Vì vậy V12 làm 3 việc, giữ nguyên nguyên tắc V9 (PD chỉ do model đã kiểm chứng quyết định).

## 1. Thu thập thêm (form "Thông tin bổ sung")

Trường mới, đều tuỳ chọn và cần tích đồng ý: tình trạng nhà ở (sở hữu / trả góp / thuê / ở cùng gia đình / khác), tiền thuê hoặc tiền trả góp nhà, có gia đình hay không, số người trong hộ, số người phụ thuộc, tổng thu nhập cả hộ, thu nhập vợ/chồng, thu nhập khác. Có kiểm tra ở backend: tiền thuê chỉ hợp lệ khi chọn "thuê", người phụ thuộc phải nhỏ hơn quy mô hộ, "sống một mình" thì quy mô = 1.

## 2. Chỉ số gánh nặng chi trả (hiển thị ngay, không đổi PD)

`backend/services/affordability.py` tính bằng phép chia đơn giản: tiền nhà/thu nhập, DTI, tổng nghĩa vụ/thu nhập, thu nhập còn lại (tổng và theo đầu người), biến động thu nhập 6 tháng. Dùng thu nhập cả hộ khi có chung chi tiêu, không thì thu nhập cá nhân. Doanh thu kinh doanh **không** được coi là thu nhập. Trả về `affordability` trong kết quả dự đoán, kèm cảnh báo (nhập trùng, thiếu số, hộ < cá nhân) và danh sách trường còn thiếu.

Ngưỡng (28% nhà ở, 36% DTI, 43% trần, 50%/65% tổng nghĩa vụ, CV 25%/40%) theo quy ước cho vay nhà ở phổ biến, **không phải quy định pháp lý Việt Nam**; chỉnh ở `THRESHOLDS` theo chính sách của tổ chức. Mức "Gánh nặng thấp/trung bình/cao" **không phải** mức rủi ro vỡ nợ.

## 3. Đường đi để đưa biến vào model một cách có bằng chứng

1. `src/features/applicant_features.py` cố định tên và cách tính cột (quy NT$, thiếu = NaN, không dùng tên/SĐT/quê quán/tuổi riêng).
2. Thu dữ liệu thật: mỗi dòng = một khách tại **ngày chốt đặc trưng** + nhãn `DEFAULT_OBSERVED` quan sát **sau** ngày đó (ví dụ vỡ nợ trong 12 tháng). Dùng `snapshot_date` để chia train/test theo thời gian.
3. Chạy `python scripts/evaluate_applicant_features.py --csv data/labelled_applicants.csv`: so sánh (A) chỉ đặc trưng thẻ với (B) thẻ + đặc trưng người vay, cùng cách chia, cùng thuật toán; báo AUC, PR-AUC và khoảng tin cậy bootstrap của ΔAUC. Script từ chối chạy nếu dưới 2.000 dòng hoặc dưới 200 ca vỡ nợ.
4. Chỉ khi ΔAUC có ý nghĩa và ổn định qua nhiều seed, calibration tốt, kiểm tra công bằng đạt thì mới huấn luyện model mới, cập nhật manifest SHA-256 và đưa vào phục vụ.

Lưu ý dữ liệu tự khai từ web **không có nhãn** vỡ nợ, nên không tự thành tập huấn luyện; cần ghép với kết quả trả nợ thực tế từ tổ chức cho vay.

## Chạy kiểm thử

`python -m pytest tests/test_v12_affordability.py -q` (18 test; 2 test cuối dùng dữ liệu giả lập chỉ để kiểm cơ chế, không phải bằng chứng thực tế).

## 4. Home Credit (Kaggle) — dùng bảng mô tả cột để thêm đầu vào

Bảng `HomeCredit_columns_description.csv` cho thấy bộ này có sẵn những biến UCI thiếu. Đối chiếu với form web:

| Cột Home Credit | Đầu vào web | Ghi chú |
|---|---|---|
| `AMT_INCOME_TOTAL` | `monthly_income` | đơn vị thời gian không rõ; dữ liệu cho thấy cùng kỳ với `AMT_ANNUITY` (tỷ lệ trung vị 0,17) nên không chia 12 |
| `NAME_HOUSING_TYPE`, `FLAG_OWN_REALTY` | `housing_status` | Rented → RENT, With parents → FAMILY, House + sở hữu → OWNED, còn lại OTHER |
| `CNT_FAM_MEMBERS`, `CNT_CHILDREN` | `household_size`, `num_dependents`, `has_family` | phụ thuộc được cắt < quy mô hộ |
| `AMT_ANNUITY` | `monthly_debt_payment` | khoản trả mỗi kỳ của khoản vay |
| `DAYS_EMPLOYED` | `employment_months` | 365243 là mã "không đi làm", coi là thiếu |
| `FLAG_OWN_CAR`, `OWN_CAR_AGE` | `owns_car`, `car_age_years` | **mới thêm ở V12b** |
| `AMT_REQ_CREDIT_BUREAU_*` | `credit_enquiries_12m` | **mới thêm** (cộng các cửa sổ ≤ 12 tháng) |
| `previous_application` bị từ chối | `prior_loan_refusals` | **mới thêm** (khi có bảng previous_application) |
| `EXT_SOURCE_1..3` | (tương ứng `recent_credit_score` tự khai) | điểm ngoài rất mạnh, nên báo kết quả cả khi có và không có |

**Cố ý không dùng:** `CODE_GENDER`, `DAYS_BIRTH`, vùng, cờ giấy tờ, thông tin toà nhà, social circle — dễ thiên lệch/proxy, và người dùng web không có để nhập. **Không có** trong Home Credit: tiền thuê nhà, thu nhập cả hộ; hai biến này vẫn thu trên web nhưng chưa học được hệ số.

Chạy (cần `application_train.csv` thật từ Kaggle):

```
python scripts/evaluate_applicant_features.py --format homecredit --csv data/application_train.csv --nrows 50000
```
Bỏ `--nrows` để chạy toàn bộ (~307.000 dòng, mất vài phút vì mỗi dòng đi qua kiểm tra schema). Kết quả báo hai baseline: không có và có điểm ngoài EXT_SOURCE. Home Credit không có ngày chốt nên chia ngẫu nhiên phân tầng, không phải chia theo thời gian.


## 5. Kết quả thật trên Home Credit (307.511 hồ sơ, tỷ lệ TARGET = 8,07%)

Nguồn: bản `jlh/home-credit` trên Hugging Face (khớp 307.511 dòng, tỷ lệ TARGET 8,07% và dòng đầu của application_train). Chia ngẫu nhiên phân tầng 80/20 (246.008 train, 61.503 test), HistGradientBoosting, bootstrap 1.000 lần, 3 seed.

| Baseline | Seed | AUC chỉ đặc trưng cơ bản | AUC thêm đặc trưng người vay | ΔAUC (95% CI) |
|---|---|---|---|---|
| Không có điểm ngoài | 42 | 0,6221 | 0,6583 | +0,0361 (+0,0300…+0,0422) |
| | 7 | 0,6163 | 0,6602 | +0,0437 (+0,0380…+0,0502) |
| | 123 | 0,6202 | 0,6601 | +0,0396 (+0,0335…+0,0461) |
| Có EXT_SOURCE_1..3 | 42 | 0,7395 | 0,7470 | +0,0074 (+0,0051…+0,0096) |
| | 7 | 0,7359 | 0,7446 | +0,0087 (+0,0064…+0,0110) |
| | 123 | 0,7347 | 0,7451 | +0,0104 (+0,0078…+0,0127) |

Chỉ riêng đặc trưng người vay (không có gì khác) đạt AUC ≈ 0,625.

Đóng góp theo nhóm (seed 42, thêm từng nhóm vào baseline):

| Nhóm | Δ khi không có điểm ngoài | Δ khi có điểm ngoài |
|---|---|---|
| Thời gian đi làm | +0,0248 | +0,0047 |
| Thu nhập + gánh trả nợ (annuity/thu nhập) | +0,0156 | +0,0019 |
| Ô tô | +0,0035 | +0,0010 |
| Loại nhà ở | +0,0031 | +0,0001 |
| Hộ gia đình | +0,0010 | −0,0001 |
| Số lần bị tra cứu | +0,0009 | −0,0007 |

Tỷ lệ TARGET = 1 theo loại nhà ở: nhà thuê 12,3% (n = 4.881), ở cùng gia đình 11,7% (14.840), nhà sở hữu 7,8% (199.197), khác 7,8% (88.593). Theo gánh trả (annuity / thu nhập), nhóm thấp nhất 7,2%, các nhóm cao 8,5–8,7%.

**Cách đọc đúng:**
- Cải thiện có ý nghĩa thống kê và lặp lại ở cả 3 seed, nhưng **nhỏ khi đã có điểm tín dụng ngoài** (+0,007…+0,010 AUC).
- Nhà ở: người thuê/ở nhờ vỡ nợ nhiều hơn rõ rệt (12% so với 8%), nhưng khi đã có các biến khác thì đóng góp thêm gần bằng 0 vì nó trùng thông tin với thu nhập, thời gian đi làm.
- Thời gian đi làm là biến mạnh nhất, nhưng cần thận trọng: (a) 18% hồ sơ có mã 365243 (hưu trí/không đi làm) bị coi là thiếu nên "thiếu" cũng mang thông tin; (b) thâm niên liên quan chặt với tuổi, vốn bị loại có chủ ý vì lo thiên lệch.
- Dữ liệu là khoản vay tiêu dùng của Home Credit (nhãn: trễ hạn ở các kỳ đầu), không phải thẻ tín dụng Đài Loan; chia ngẫu nhiên, không theo thời gian; không có tiền thuê nhà và thu nhập cả hộ. Không thể mang hệ số sang model UCI hay áp cho khách Việt Nam; kết quả chỉ chứng minh các loại biến này có giá trị dự báo khi có dữ liệu thật.

## 6. V12c — Phần mở rộng (khả năng chi trả bổ trợ model UCI)

Form chỉ còn: thu nhập cá nhân; nhà ở (thuê/trả góp thì số tiền mỗi tháng); nếu UCI MARRIAGE = 1 (đã kết hôn) thì số người trong hộ, người phụ thuộc, chi phí gia đình/con cái; trả nợ thẻ/tín dụng; ô tô (đã trả đủ / còn góp + số tiền mỗi tháng); số lần bị từ chối vay; ngày vay gần nhất; các khoản vay ngoài. Các trường cũ vẫn được API chấp nhận nhưng không hiện trên form.

- Phần còn lại = thu nhập − (nhà ở + nợ thẻ + xe + vay ngoài + chi phí gia đình). Thêm kiểm tra `residual_share` (chú ý < 20%, cao ≤ 10%), vay gần nhất ≤ 3 tháng, từ chối ≥ 2 lần.
- Ví dụ: lương 20tr, thuê 5tr, gia đình 5tr, thẻ 3tr, xe 3tr, vay ngoài 2tr → nhà 25%, DTI 40%, nghĩa vụ 65%, còn lại 2tr (10%) → gánh nặng CAO.
- `combine_with_model`: gánh nặng CAO → nâng mức rủi ro của model +1 bậc (tối đa 5), kèm lý do. Đây là quy tắc chính sách cấu hình được trong `THRESHOLDS`, KHÔNG học từ dữ liệu; PD không đổi.

### 6b. Ngưỡng chính sách V12d (thay cho ngưỡng 28/36/43)
Model 1 (UCI) và form cũ (họ tên, SĐT, Gmail, 6 tháng thẻ tín dụng…) giữ nguyên. Phần mở rộng (model 2) có thêm thu nhập 6 tháng. Vượt ngưỡng nào là tăng rủi ro (+1 bậc):
tiền nhà > 20% thu nhập; tiền góp xe > 15%; nhà + xe > 35%; trả nợ (thẻ, ngân hàng, tín dụng khác, vay ngoài; không gồm xe) > 35%; chi phí gia đình/người phụ thuộc > 30%. Đúng bằng ngưỡng thì chưa tính là vượt. Ngưỡng nhà 20% áp cho cả nhà thuê lẫn trả góp.

## 7. V19 — Điều chỉnh mặt bằng PD
UCI vỡ nợ ~22% nên PD cao hơn thực tế. `adjust_pd` nhân odds với `PD_ODDS_FACTOR` = 0.425 (40% → 22%, 50% → 30%, PD trung bình 22% → ~10.8%). Đơn điệu nên thứ hạng và AUC không đổi. Đặt `PD_TARGET_BASE_RATE` (ví dụ 0.05) để dùng prior shift theo mức nền mong muốn; `PD_ODDS_FACTOR=1` để tắt. PD gốc trả ở `probability_default_uci`. Ngưỡng mức rủi ro 1–5 giữ nguyên. Không học từ dữ liệu thật.

## 8. V20 — Model 2 và gộp với model 1
- `scripts/train_model2.py` huấn luyện HistGradientBoosting trên Home Credit (không PCA), lưu `models/v20/`. Biến: debt_ratio, nhà ở, có ô tô, quy mô hộ, tỷ lệ phụ thuộc. AUC hold-out ≈ 0.549 (yếu: chỉ dùng được biến có ở cả hai phía; không dùng thu nhập tuyệt đối).
- `backend/services/model2_service.py`: `logit(PD_cuối) = logit(PD1) + w·độ_đầy_đủ·(logit(PD2) − logit_trung_bình)`, w = `MODEL2_WEIGHT` (0.5), trần dịch ±1.5. Thiếu thu nhập hoặc chưa có model 2 -> PD cuối = PD1.
- Tiền thuê nhà, tiền góp xe, chi phí gia đình, số lần bị từ chối, ngày vay gần nhất không có trong Home Credit nên chỉ do quy tắc ngưỡng chính sách xử lý.
- Giả định độc lập giữa hai model; PD cuối là ước lượng có cấu trúc, không phải xác suất đã kiểm chứng.
