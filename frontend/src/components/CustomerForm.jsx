import { useLanguage } from '../context/LanguageContext.jsx'
import CurrencyAmountInput from './CurrencyAmountInput.jsx'


// ---------------------------------------------------------------------------
export const initialFinancialState = {
  LIMIT_BAL: 0, SEX: '', EDUCATION: '', MARRIAGE: '', AGE: 0,
  PAY_1: '', PAY_2: '', PAY_3: '', PAY_4: '', PAY_5: '', PAY_6: '',
  BILL_AMT1: 0, BILL_AMT2: 0, BILL_AMT3: 0, BILL_AMT4: 0, BILL_AMT5: 0, BILL_AMT6: 0,
  PAY_AMT1: 0, PAY_AMT2: 0, PAY_AMT3: 0, PAY_AMT4: 0, PAY_AMT5: 0, PAY_AMT6: 0,
}

export const COMBINED_FIELDS = [
  'LIMIT_BAL', 'SEX', 'EDUCATION', 'MARRIAGE', 'AGE',
  'PAY_1', 'PAY_2', 'PAY_3', 'PAY_4', 'PAY_5', 'PAY_6',
  'PAY_AMT1', 'PAY_AMT2', 'PAY_AMT3', 'PAY_AMT4', 'PAY_AMT5', 'PAY_AMT6',
]
export const BILL_FIELDS = ['BILL_AMT1', 'BILL_AMT2', 'BILL_AMT3', 'BILL_AMT4', 'BILL_AMT5', 'BILL_AMT6']

// Các trường dropdown bắt buộc chọn (không được để trống khi submit)
export const REQUIRED_SELECT_FIELDS = ['SEX', 'EDUCATION', 'MARRIAGE', 'PAY_1', 'PAY_2', 'PAY_3', 'PAY_4', 'PAY_5', 'PAY_6']

// Giới hạn min/max cho từng trường số — chặn nhập giá trị vô lý (vd. tuổi 200).
// Khớp với khoảng giá trị thật trong bộ dữ liệu UCI Default of Credit Card
// Clients, trừ AGE giới hạn 18-75 theo yêu cầu thực tế nghiệp vụ cho vay.
export const FIELD_LIMITS = {
  AGE: { min: 18, max: 75 },
  LIMIT_BAL: { min: 1000, max: 1000000 },
}
for (let i = 1; i <= 6; i++) {
  FIELD_LIMITS[`BILL_AMT${i}`] = { min: -1000000, max: 2000000 } // dư nợ có thể âm (dư có)
  FIELD_LIMITS[`PAY_AMT${i}`] = { min: 0, max: 2000000 }
}

// Các trường tiền tệ — nhập theo đơn vị người dùng chọn (mặc định VNĐ), ngay dưới ô hiện số NT$ chính xác;
// giá trị giữ trong form luôn là NT$ (không làm tròn).
// (xem CurrencyAmountInput.jsx) trước khi gửi lên model.
const CURRENCY_FIELDS = new Set([
  'LIMIT_BAL',
  'BILL_AMT1', 'BILL_AMT2', 'BILL_AMT3', 'BILL_AMT4', 'BILL_AMT5', 'BILL_AMT6',
  'PAY_AMT1', 'PAY_AMT2', 'PAY_AMT3', 'PAY_AMT4', 'PAY_AMT5', 'PAY_AMT6',
])

function optionsKeyFor(field) {
  if (/^PAY_[1-6]$/.test(field)) return 'PAY_STATUS'
  if (['SEX', 'EDUCATION', 'MARRIAGE'].includes(field)) return field
  return null
}

/**
 * Chỉ render DANH SÁCH Ô NHẬP (không có <fieldset>/khung riêng) — để component
 * cha (RiskPrediction.jsx) tự quyết định đặt khung. Gắn chặt với model ML đã
 * huấn luyện, không tự sinh theo DB.
 */
export function FinancialFields({ fields, value, onChange, currency = "VND", autoMap = {} }) {
  const { t } = useLanguage()

  const handleNumberChange = (field) => (e) => {
    const raw = e.target.value
    // Cho phép Ô RỖNG tạm thời trong lúc gõ (vd. xoá "0" để gõ số khác) — nếu
    // ép về 0 ngay khi rỗng, người dùng không bao giờ xoá được số 0 mặc định.
    onChange(field, raw === '' ? '' : Number(raw))
  }

  const handleNumberBlur = (field) => (e) => {
    // Rời khỏi ô mà vẫn để trống -> coi như 0 (giá trị số luôn phải có để gửi lên model).
    if (e.target.value === '') onChange(field, 0)
  }

  const handleSelectChange = (e) => {
    const { name, value: v } = e.target
    onChange(name, v === '' ? '' : Number(v))
  }

  return (
    <>
      {fields.map((field) => {
        const optKey = optionsKeyFor(field)
        const options = optKey ? t(`options.${optKey}`) : null
        const limits = FIELD_LIMITS[field]
        return (
          <div key={field} className="customer-form-field">
            <label>{t(`fields.${field}`)}</label>
            {options ? (
              <select name={field} value={value[field]} onChange={handleSelectChange}>
                <option value="">{t('validation.selectPlaceholder')}</option>
                {Object.entries(options).map(([val, text]) => (
                  <option key={val} value={val}>{text}</option>
                ))}
              </select>
            ) : CURRENCY_FIELDS.has(field) ? (
              <>
                <CurrencyAmountInput
                  currency={currency}
                  value={value[field]}
                  min={limits?.min}
                  max={limits?.max}
                  disabled={autoMap[field] === 'na'}
                  onChange={(v) => onChange(field, v)}
                />
                {/* Số đã trả: tự điền theo trạng thái trả nợ (xem utils/repayment.js) */}
                {/^PAY_AMT[1-6]$/.test(field) && autoMap[field] !== 'na' && (
                  <p style={{ fontSize: 11, color: '#64748b', margin: '2px 0 0' }}>
                    {Number(field.slice(-1)) < 6
                      ? `Tiền trả trong tháng ${field.slice(-1)} cho hoá đơn (chi tiêu) của tháng ${Number(field.slice(-1)) + 1}.`
                      : 'Tiền trả trong tháng 6 cho nợ cũ trước kỳ ghi nhận.'}
                  </p>
                )}
                {autoMap[field] === 'na' && (
                  <p style={{ fontSize: 11, color: '#64748b', margin: '2px 0 0' }}>{t('repayment.autoNa')}</p>
                )}
                {autoMap[field] === 'auto' && (
                  <p style={{ fontSize: 11, color: '#2563eb', margin: '2px 0 0' }}>{t('repayment.autoFull')}</p>
                )}
              </>
            ) : (
              <input
                type="number"
                name={field}
                value={value[field]}
                min={limits?.min}
                max={limits?.max}
                onChange={handleNumberChange(field)}
                onBlur={handleNumberBlur(field)}
              />
            )}
          </div>
        )
      })}
    </>
  )
}

export default FinancialFields
