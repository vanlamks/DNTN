import { FX_SNAPSHOT, DEFAULT_CURRENCY, SUPPORTED_CURRENCIES, isSupportedCurrency, fromNtd, formatMoney, formatNtd } from '../utils/exchangeRates.js'
import { autoPayRule, repaymentWarnings } from '../utils/repayment.js'
import OverdueCalculator from '../components/OverdueCalculator.jsx'
import MonthlyHistory from '../components/MonthlyHistory.jsx'
import { useState, useEffect } from 'react'
import { usePersistedState, clearFormMemory } from '../hooks/usePersistedState.js'
import { useNavigate } from 'react-router-dom'
import {
  FinancialFields, initialFinancialState, COMBINED_FIELDS, BILL_FIELDS,
  REQUIRED_SELECT_FIELDS, FIELD_LIMITS,
} from '../components/CustomerForm.jsx'
import CustomerIdentityForm from '../components/CustomerIdentityForm.jsx'
import PredictionResult from '../components/PredictionResult.jsx'
import ApplicantContextForm from '../components/ApplicantContextForm.jsx'
import AffordabilityPanel from '../components/AffordabilityPanel.jsx'
import PredictionNotes from '../components/PredictionNotes.jsx'
import { usePrediction } from '../hooks/usePrediction'
import { getMyProfile } from '../services/customerApi'
import { useLanguage } from '../context/LanguageContext.jsx'
import { useFormText } from '../i18n/formText.js'

const CURRENCY_KEY = 'credit-risk-pca:currency'
const LOCALE = { vi: 'vi-VN', en: 'en-US', zh: 'zh-CN' }
const RATE_LABEL = { vi: 'Tỷ giá tham chiếu', en: 'Reference rates', zh: '参考汇率' }

// Đơn vị nhập tiền do NGƯỜI DÙNG chọn và được nhớ lại; mặc định VNĐ (không mặc định NT$).
function useStoredCurrency() {
  const [currency, setCurrency] = useState(() => {
    try {
      const saved = window.localStorage.getItem(CURRENCY_KEY)
      return isSupportedCurrency(saved) ? saved : DEFAULT_CURRENCY
    } catch {
      return DEFAULT_CURRENCY
    }
  })
  useEffect(() => {
    try { window.localStorage.setItem(CURRENCY_KEY, currency) } catch { /* bỏ qua */ }
  }, [currency])
  return [currency, setCurrency]
}

// Mọi trường số của 23 đầu vào model phải có giá trị: rỗng/null/NaN -> 0 (không bao giờ gửi null lên model).
function sanitizeFinancial(f) {
  const out = { ...f }
  for (const k of Object.keys(out)) {
    if (REQUIRED_SELECT_FIELDS.includes(k)) continue
    const n = typeof out[k] === 'number' ? out[k] : Number(out[k])
    out[k] = out[k] === '' || out[k] == null || !Number.isFinite(n) ? 0 : n
  }
  return out
}

// Phần mở rộng (khi người dùng chọn dùng): các mục có dấu * phải có giá trị, số tiền không được null.
function validateContext(c, married, ft) {
  const errs = []
  if (!(c.monthly_income > 0)) errs.push(ft('vIncome'))
  if (!c.housing_status) errs.push(ft('vHousing'))
  if ((c.housing_status === 'RENT' || c.housing_status === 'MORTGAGE') && c[c.housing_status === 'RENT' ? 'monthly_rent' : 'monthly_mortgage_payment'] == null)
    errs.push(ft('vHousingAmt'))
  if (c.owns_car == null) errs.push(ft('vCar'))
  if (c.owns_car === true && !c.car_financing) errs.push(ft('vCarFin'))
  if (c.car_financing === 'INSTALLMENT' && c.monthly_car_payment == null) errs.push(ft('vCarPay'))
  if (c.monthly_card_payment == null) errs.push(ft('vCard'))
  if (married && !(c.household_size >= 1)) errs.push(ft('vHousehold'))
  if (c.num_dependents > 0 && !(c.household_size >= 1)) errs.push(ft('vDependents'))
  return errs
}

function validateFinancial(financial, t, currency, locale) {
  const errors = []

  const missing = REQUIRED_SELECT_FIELDS.filter((f) => financial[f] === '')
  if (missing.length > 0) {
    errors.push(t('validation.missingFields')(missing.map((f) => t(`fields.${f}`))))
  }

  const ageLimit = FIELD_LIMITS.AGE
  if (financial.AGE < ageLimit.min || financial.AGE > ageLimit.max) {
    errors.push(t('validation.ageRange')(ageLimit.min, ageLimit.max))
  }

  if (!(financial.LIMIT_BAL > 0)) {
    errors.push(t('validation.limitBalRequired'))
  }

  // Giới hạn theo NT$ (khớp dữ liệu huấn luyện). Thông báo hiện khoảng theo ĐƠN VỊ NGƯỜI DÙNG
  // đang dùng, kèm NT$ tương ứng, để người dùng không phải tự đổi tiền.
  const range = (n) => (currency === 'NTD'
    ? formatNtd(n, locale)
    : `${formatMoney(fromNtd(n, currency), currency, locale)} (≈ ${formatNtd(n, locale)})`)
  for (const [field, limit] of Object.entries(FIELD_LIMITS)) {
    if (field === 'AGE') continue // đã kiểm tra riêng ở trên
    const v = financial[field]
    if (v < limit.min || v > limit.max) {
      errors.push(t('validation.amountOutOfRangeFx')(t(`fields.${field}`), range(limit.min), range(limit.max)))
    }
  }

  for (let i = 1; i <= 6; i++) {
    const pay = financial[`PAY_${i}`]
    const bill = financial[`BILL_AMT${i}`]
    if (pay === -2 && bill !== 0) {
      errors.push(t('validation.inconsistentPayBill')(i))
    }
  }

  return errors
}

export default function RiskPrediction() {
  const { t, lang } = useLanguage()
  const ft = useFormText()
  const locale = LOCALE[lang] || 'vi-VN'
  const { predict, prediction, loading, error } = usePrediction()
  const navigate = useNavigate()

  // Các ô đã nhập được nhớ theo tab: quay lại từ trang Phân tích/Giải thích vẫn còn để sửa.
  const [identity, setIdentity] = usePersistedState('credit_form_identity', {})
  const [applicantContext, setApplicantContext] = usePersistedState('credit_form_context', {})
  const [contextConsent, setContextConsent] = usePersistedState('credit_form_consent', false)
  const [currency, setCurrency] = useStoredCurrency()
  const [financial, setFinancial] = usePersistedState('credit_form_financial', initialFinancialState)
  // Ô "đã trả" mà người dùng đã tự sửa -> không bị tự điền ghi đè nữa.
  const [touched, setTouched] = usePersistedState('credit_form_touched', {})
  // Chi tiêu mới từng tháng (NT$) do người dùng nhập; dư nợ BILL_AMT được tự tính từ đây (không gửi lên API).
  const [spend, setSpend] = usePersistedState('credit_form_spend', { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0 })
  const [openingDebt, setOpeningDebt] = usePersistedState('credit_form_opening', 0)
  const [validationErrors, setValidationErrors] = useState([])

  // Đã đăng nhập: tự nhớ họ tên/SĐT/Gmail đã lưu trong hồ sơ của mình
  useEffect(() => {
    if (!sessionStorage.getItem('credit_access_token')) return
    getMyProfile().then((r) => {
      const c = r.customer
      if (c) setIdentity((prev) => ({ full_name: c.full_name || '', phone: c.phone || '', email: c.email || '', address: c.address || '', ...prev }))
    }).catch(() => {})
  }, [])
  const canAnalyze = (() => { try { return JSON.parse(sessionStorage.getItem('credit_permissions') || '[]').includes('ANALYTICS_VIEW') } catch { return false } })()
  const handleIdentityChange = (name, val) => setIdentity((prev) => ({ ...prev, [name]: val }))
  const handleFinancialChange = (name, val) => {
    if (/^PAY_AMT[1-6]$/.test(name) && financial[name] !== val) setTouched((p) => ({ ...p, [name]: true }))
    // Đổi trạng thái trả nợ của kỳ nào -> cho phép tự điền lại ô "đã trả" của kỳ đó.
    const st = /^PAY_([1-5])$/.exec(name)
    if (st) setTouched((p) => ({ ...p, [`PAY_AMT${st[1]}`]: false }))
    setFinancial((prev) => ({ ...prev, [name]: val }))
  }
  const handleApplicantChange = (name, val) => setApplicantContext(prev => ({...prev,[name]:val}))
  const handleFound = (found) => {
    const { last_financial_data } = found
    const identityFields = Object.fromEntries(['full_name', 'phone', 'email', 'address'].filter((k) => found[k] != null).map((k) => [k, found[k]]))
    setIdentity((prev) => ({ ...prev, ...identityFields }))
    if (last_financial_data) {
      const merged = { ...financial, ...last_financial_data }
      setFinancial(merged)
      // Suy ra chi tiêu từng tháng từ dư nợ + số đã trả của hồ sơ cũ để dư nợ tự tính ra lại đúng số cũ.
      const sp = {}
      for (let i = 1; i <= 6; i++) {
        const next = i < 6 ? Number(merged[`BILL_AMT${i + 1}`]) || 0 : 0
        sp[i] = Math.max(0, (Number(merged[`BILL_AMT${i}`]) || 0) - next + (Number(merged[`PAY_AMT${i}`]) || 0))
      }
      setSpend(sp); setOpeningDebt(0)
      // Dữ liệu khách cũ là số thật -> không để tự điền ghi đè.
      setTouched({ PAY_AMT1: true, PAY_AMT2: true, PAY_AMT3: true, PAY_AMT4: true, PAY_AMT5: true })
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    const cleaned = sanitizeFinancial(financial)
    setFinancial(cleaned)
    const errors = validateFinancial(cleaned, t, currency, locale)
    if (contextConsent) errors.push(...validateContext(applicantContext, String(cleaned.MARRIAGE) === '1', ft))
    if (errors.length > 0) {
      setValidationErrors(errors)
      return
    }
    setValidationErrors([])
    try {
      const result = await predict({ identity: Object.fromEntries(['full_name', 'phone', 'email', 'address'].filter((k) => identity[k] != null && identity[k] !== '').map((k) => [k, identity[k]])), financial: cleaned, applicant_context: contextConsent ? applicantContext : null })
      // Nhớ SĐT/Gmail để điền sẵn vào form đăng ký, kể cả khi lần này không có claim_token.
      try { sessionStorage.setItem('credit_claim_identity', JSON.stringify({ full_name: identity.full_name || '', phone: identity.phone || '', email: identity.email || '' })) } catch { /* bỏ qua */ }
      if (result?.claim_token) sessionStorage.setItem('credit_claim_token', result.claim_token)
    } catch {
      // error đã được set trong hook, hiển thị bên dưới
    }
  }

  // Tự tính dư nợ cuối từng tháng (từ tháng 6 xa nhất về tháng 1):
  //   đang nợ = nợ đầu tháng + chi tiêu mới;  số đã trả KHÔNG được vượt "đang nợ" (tự cắt về mức tối đa);  dư nợ cuối = đang nợ − đã trả.
  const payKey = [1, 2, 3, 4, 5, 6].map((i) => `${financial[`PAY_${i}`]}|${financial[`PAY_AMT${i}`]}`).join(',')
  useEffect(() => {
    setFinancial((prev) => {
      let closing = Number(openingDebt) || 0
      let next = prev
      for (let i = 6; i >= 1; i--) {
        const none = Number(prev[`PAY_${i}`]) === -2 && prev[`PAY_${i}`] !== ''
        const owed = closing + (none ? 0 : Number(spend[i]) || 0)
        const cap = Math.max(0, owed)
        let paid = prev[`PAY_AMT${i}`] === '' ? 0 : Number(prev[`PAY_AMT${i}`]) || 0
        if (paid > cap + 0.011) {
          paid = Math.round(cap * 1e6) / 1e6
          if (next === prev) next = { ...prev }
          next[`PAY_AMT${i}`] = paid
        }
        closing = owed - paid
        // Giữ 6 chữ số thập phân NT$ (không làm tròn xu): làm tròn 0,01 NT$ ≈ 7,8 VNĐ gây lẻ tiền khi tự điền số đã trả.
        const v = Math.round(closing * 1e6) / 1e6
        if (prev[`BILL_AMT${i}`] !== v) {
          if (next === prev) next = { ...prev }
          next[`BILL_AMT${i}`] = v
        }
      }
      return next
    })
  }, [spend, openingDebt, payKey])

  // Tự điền "số đã trả" theo trạng thái trả nợ + dư nợ kỳ trước (kỳ 1–5), xem utils/repayment.js.
  const autoKey = [1, 2, 3, 4, 5]
    .map((i) => `${financial[`PAY_${i}`]}|${financial[`BILL_AMT${i + 1}`]}`)
    .join(',')
  useEffect(() => {
    setFinancial((prev) => {
      let next = prev
      for (let i = 1; i <= 5; i++) {
        const rule = autoPayRule(prev, i)
        const f = `PAY_AMT${i}`
        if (!rule || (!rule.hidden && touched[f])) continue
        if (prev[f] !== rule.value) {
          if (next === prev) next = { ...prev }
          next[f] = rule.value
        }
      }
      return next
    })
  }, [autoKey, touched])

  const autoMap = {}
  for (let i = 1; i <= 5; i++) {
    const rule = autoPayRule(financial, i)
    const f = `PAY_AMT${i}`
    if (!rule) continue
    if (rule.hidden) autoMap[f] = 'na'
    else if (!touched[f]) autoMap[f] = 'auto'
  }

  return (
    <div>
      <h2 className="page-title">{t('riskPrediction.title')}</h2>
      <p className="page-sub">{ft('pageSub')}{' '}
        <button type="button" className="link-btn" onClick={() => { clearFormMemory(); window.location.reload() }}>{ft('restart')}</button></p>
      <form onSubmit={handleSubmit} className="card">
        <div className="currency-bar">
          <label>{t('money.unitLabel')}
            <select value={currency} onChange={e=>setCurrency(e.target.value)}>
              {SUPPORTED_CURRENCIES.map(c=><option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          <div>
            <small>{RATE_LABEL[lang] || RATE_LABEL.vi}{' '}{FX_SNAPSHOT.asOf}: 1 USD = {FX_SNAPSHOT.vndPerUnit.USD.toLocaleString(locale)} VNĐ · 1 EUR = {FX_SNAPSHOT.vndPerUnit.EUR.toLocaleString(locale)} VNĐ · 1 NT$ = {FX_SNAPSHOT.vndPerUnit.NTD.toLocaleString(locale)} VNĐ</small>
          </div>
        </div>
        <fieldset className="customer-form-group">
          <legend>{t('groups.combined')}</legend>
          <div className="customer-form-scroll">
            <div className="customer-form-grid">
              <CustomerIdentityForm value={identity} onChange={handleIdentityChange} onFound={handleFound} />
              <FinancialFields fields={COMBINED_FIELDS.filter((f) => f !== 'LIMIT_BAL' && !/^PAY(_AMT)?_?[1-6]$/.test(f))} value={financial} onChange={handleFinancialChange} currency={currency} autoMap={autoMap} />
            </div>
          </div>
        </fieldset>

        <MonthlyHistory financial={financial} onFinancial={handleFinancialChange} spend={spend}
          onSpend={(i, v) => setSpend((p) => ({ ...p, [i]: v }))} opening={openingDebt} onOpening={setOpeningDebt}
          currency={currency} autoMap={autoMap} />
        {repaymentWarnings(financial).length > 0 && (
          <div className="form-warnings" style={{ margin: '8px 0' }}>
            {repaymentWarnings(financial).map((w, i) => <p key={i} style={{ margin: '2px 0', fontSize: 12, color: '#92400e' }}>ⓘ {t(`repayment.warn.${w.code}`)(w.period)}</p>)}
          </div>
        )}
        <OverdueCalculator defaultCurrency={currency} />
        <details style={{ marginTop: 18 }}>
          <summary style={{ cursor: 'pointer', fontWeight: 600, color: '#2563eb' }}>
            {ft('extSummary')}{contextConsent ? ft('extUsing') : ''}
          </summary>
          <ApplicantContextForm value={applicantContext} onChange={handleApplicantChange} marriage={financial.MARRIAGE} currency={currency} />
          <label style={{display:'flex',gap:8,alignItems:'start',fontSize:13,margin:'12px 0'}}>
            <input type="checkbox" checked={contextConsent} onChange={e=>{ const on = e.target.checked; setContextConsent(on); if (on) setApplicantContext(p => ({ monthly_card_payment: 0, prior_loan_refusals: 0, ...p })) }}/>
            {ft('extConsent')}
          </label>
        </details>
        {validationErrors.length > 0 && (
          <div className="alert error" role="alert">
            {validationErrors.map((msg, i) => <p key={i} style={{ margin: '2px 0' }}>{msg}</p>)}
          </div>
        )}

        <div className="form-actions">
          <button type="submit" className="primary" disabled={loading}>
            {loading ? t('riskPrediction.submitting') : t('riskPrediction.submit')}
          </button>
        </div>
      </form>
      {error && <div className="alert error" role="alert">{error}</div>}
      <PredictionResult result={prediction} autoScroll />
      {prediction?.affordability && <AffordabilityPanel data={prediction.affordability} ensemble={prediction.ensemble} detailed={canAnalyze} />}
      <PredictionNotes result={prediction} detailed={canAnalyze} />
      {prediction && (
        <div className="card" style={{ display: 'flex', gap: 14, alignItems: 'center', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 280px' }}>
            <b>{ft('scenTitle')}</b>
            <div style={{ fontSize: 13, color: '#64748b', marginTop: 2 }}>{ft('scenDesc')}</div>
          </div>
          <button type="button" className="primary" onClick={() => navigate('/scenario')}>{ft('scenBtn')}</button>
        </div>
      )}
      {prediction?.claim_token && <p><button className="primary" onClick={() => navigate('/account')}>{ft('claimBtn')}</button></p>}
      {prediction && (JSON.parse(sessionStorage.getItem('credit_permissions') || '[]').includes('ANALYTICS_VIEW')) && (
        <button className="primary" onClick={() => navigate('/explain')}>
          {t('riskPrediction.viewShap')}
        </button>
      )}
    </div>
  )
}
