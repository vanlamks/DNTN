import { useEffect } from 'react'
import ExternalLoansForm from './ExternalLoansForm.jsx'
import { useFormText } from '../i18n/formText.js'
import { useLanguage } from '../context/LanguageContext.jsx'

const HOUSING_KEYS = ['OWNED', 'MORTGAGE', 'RENT', 'FAMILY']
const toNum = (v) => (v === '' ? null : Number(v))
// QUAN TRỌNG: Star và F phải nằm NGOÀI component cha. Nếu định nghĩa trong hàm render, mỗi lần gõ phím React coi đó là
// component mới, huỷ rồi dựng lại ô nhập nên con trỏ bị "văng ra" sau mỗi ký tự.
const Star = () => { const ft = useFormText(); return <span style={{ color: '#dc2626' }} title={ft('required')}>*</span> }
function F({ k, label, hint, min = 0, req, value, onChange }) {
  return (
    <div className="customer-form-field">
      <label>{label}{req && <> <Star /></>}</label>
      <input type="number" min={min} step="any" value={value[k] ?? ''} onChange={(e) => onChange(k, toNum(e.target.value))} />
      {hint && <small style={{ color: '#64748b' }}>{hint}</small>}
    </div>
  )
}
const today = new Date().toISOString().slice(0, 10)

/**
 * Phần mở rộng (tự khai, chưa xác minh) hỗ trợ đánh giá khả năng chi trả.
 * PD của model UCI KHÔNG đổi; hệ thống chỉ tính gánh nặng chi trả và có thể nâng mức rủi ro theo quy tắc chính sách.
 * `marriage`: mã MARRIAGE của UCI (1 = đã kết hôn) -> chỉ khi đã kết hôn mới hỏi số người trong hộ / người phụ thuộc.
 */
export default function ApplicantContextForm({ value, onChange, marriage, currency = 'VND' }) {
  // Dùng chung MỘT đơn vị tiền với phần trên của form (không có ô chọn riêng).
  const cur = currency
  const ft = useFormText()
  const { lang } = useLanguage()
  useEffect(() => { if (value.income_currency !== currency) onChange('income_currency', currency) }, [currency])
  const married = String(marriage) === '1'
  // has_family (thu nhập cả hộ) chỉ áp dụng khi đã kết hôn; số người trong hộ / người phụ thuộc hỏi mọi người (người độc thân vẫn có thể nuôi cha mẹ, con...).
  useEffect(() => {
    if (value.has_family !== married) onChange('has_family', married)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [married])

  const setHousing = (v) => {
    onChange('housing_status', v || null)
    if (v !== 'RENT') onChange('monthly_rent', null)
    if (v !== 'MORTGAGE') onChange('monthly_mortgage_payment', null)
  }
  const setCar = (v) => {
    const has = v === '' ? null : v === 'yes'
    onChange('owns_car', has)
    if (has !== true) { onChange('car_financing', null); onChange('monthly_car_payment', null) }
  }
  const setCarFin = (v) => {
    onChange('car_financing', v || null)
    if (v !== 'INSTALLMENT') onChange('monthly_car_payment', null)
  }
  // Marriage đổi -> ngữ cảnh gia đình: người chưa kết hôn được coi là hộ 1 người
  const sizeBad = value.household_size != null && value.num_dependents != null && value.num_dependents >= value.household_size

  return (
    <fieldset className="customer-form-group">
      <legend>{ft('ctxLegend')}</legend>
      <p style={{ fontSize: 12, color: '#64748b' }}>
        {ft('ctxIntro', cur)}
      </p>
      <p style={{ fontSize: 12, color: '#b91c1c', margin: '0 0 6px' }}>{ft('ctxReq')}</p>
      <div className="customer-form-grid">
        <F value={value} onChange={onChange} k="monthly_income" label={ft('income', cur)} req />
        <div className="customer-form-field">
          <label>{ft('housingStatus')} <Star /></label>
          <select value={value.housing_status || ''} onChange={(e) => setHousing(e.target.value)}><option value="">{ft('choose')}</option>{HOUSING_KEYS.map((v) => <option key={v} value={v}>{ft('housing')[v]}</option>)}</select>
        </div>
        {value.housing_status === 'RENT' && <F value={value} onChange={onChange} k="monthly_rent" label={ft('rent', cur)} req />}
        {value.housing_status === 'MORTGAGE' && <F value={value} onChange={onChange} k="monthly_mortgage_payment" label={ft('mortgage', cur)} req />}

        {(<>
          <F value={value} onChange={onChange} k="household_size" label={ft('household')} min={1} req={married} />
          <F value={value} onChange={onChange} k="num_dependents" label={ft('dependents')} />
          <F value={value} onChange={onChange} k="household_living_expense_monthly" label={ft('living', cur)} />
        </>)}

        <F value={value} onChange={onChange} k="monthly_card_payment" label={ft('cardPay', cur)} hint={ft('cardPayHint')} req />

        <div className="customer-form-field">
          <label>{ft('ownsCar')} <Star /></label>
          <select value={value.owns_car == null ? '' : value.owns_car ? 'yes' : 'no'} onChange={(e) => setCar(e.target.value)}>
            <option value="">{ft('choose')}</option><option value="no">{ft('no')}</option><option value="yes">{ft('yes')}</option>
          </select>
        </div>
        {value.owns_car === true && (
          <div className="customer-form-field">
            <label>{ft('carFin')} <Star /></label>
            <select value={value.car_financing || ''} onChange={(e) => setCarFin(e.target.value)}>
              <option value="">{ft('choose')}</option><option value="OWNED_OUTRIGHT">{ft('carPaid')}</option><option value="INSTALLMENT">{ft('carInst')}</option>
            </select>
          </div>
        )}
        {value.owns_car === true && value.car_financing === 'INSTALLMENT' && <F value={value} onChange={onChange} k="monthly_car_payment" label={ft('carPay', cur)} req />}

        <F value={value} onChange={onChange} k="prior_loan_refusals" label={ft('refusals')} />
        <div className="customer-form-field">
          <label>{ft('lastLoan')}</label>
          <input type="date" max={today} value={value.last_loan_date || ''} onChange={(e) => onChange('last_loan_date', e.target.value || null)} />
        </div>
      </div>
      <div style={{ marginTop: 14 }}>
        <label style={{ fontWeight: 600 }}>{ft('inc6')}</label>
        <p style={{ fontSize: 12, color: '#64748b' }}>{ft('inc6Note')}</p>
        <div className="customer-form-grid">
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="customer-form-field">
              <label>{ft('month', i + 1)}</label>
              <input type="number" min="0" step="any" value={value.income_history_6m?.[i] ?? ''}
                onChange={(e) => {
                  const next = Array.from({ length: 6 }, (_, j) => value.income_history_6m?.[j] ?? null)
                  next[i] = e.target.value === '' ? null : Number(e.target.value)
                  onChange('income_history_6m', next.some((v) => v != null) ? next : null)
                }} />
            </div>
          ))}
        </div>
        {(() => {
          const hist = (value.income_history_6m || []).filter((v) => v != null)
          if (!hist.length) return null
          const avg = hist.reduce((a, b) => a + b, 0) / hist.length
          const zeros = hist.filter((v) => v === 0).length
          return (
            <div style={{ fontSize: 13, marginTop: 8, background: '#eff6ff', border: '1px solid #bfdbfe', borderRadius: 8, padding: 8 }}>
              <b>{ft('incAvg', hist.length, Math.round(avg).toLocaleString({ vi: 'vi-VN', en: 'en-US', zh: 'zh-CN' }[lang] || 'vi-VN'), cur)}</b>
              {ft('incAvgNote')}
              {zeros > 0 && <span style={{ color: '#b45309' }}>{ft('incZeros', zeros)}</span>}
            </div>
          )
        })()}
      </div>
      {sizeBad && <p style={{ color: '#b91c1c', fontSize: 13 }}>{ft('sizeBad')}</p>}

      <ExternalLoansForm value={value.external_loans || []} onChange={(loans) => onChange('external_loans', loans)} incomeCurrency={cur} incomeHistory={value.income_history_6m} monthlyIncome={value.monthly_income} existingMonthlyDebt={value.monthly_card_payment} />
    </fieldset>
  )
}
