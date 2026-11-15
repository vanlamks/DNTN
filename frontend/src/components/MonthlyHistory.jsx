import { useLanguage } from '../context/LanguageContext.jsx'
import { useFormText } from '../i18n/formText.js'
import CurrencyAmountInput from './CurrencyAmountInput.jsx'
import { FIELD_LIMITS } from './CustomerForm.jsx'
import { fromNtd, formatMoney } from '../utils/exchangeRates.js'

const LOCALE = { vi: 'vi-VN', en: 'en-US', zh: 'zh-CN' }
const EPS = 0.011   // NT$: sai số làm tròn khi đổi tiền, không coi là vượt nợ

/**
 * Lịch sử 6 tháng, mỗi tháng một thẻ gồm 3 ô: trạng thái trả nợ, chi tiêu mới, số tiền đã trả.
 * Thứ tự từ tháng 6 (xa nhất) đến tháng 1 (gần nhất) vì dư nợ tháng sau phụ thuộc tháng trước:
 *   nợ đầu tháng i = dư nợ cuối tháng i+1 (tháng 6: dư nợ còn lại từ trước)
 *   đang nợ        = nợ đầu tháng + chi tiêu mới
 *   dư nợ cuối     = đang nợ − số đã trả            (số đã trả KHÔNG được vượt "đang nợ")
 * Việc chặn số đã trả được thực thi ở đây (khi gõ) và ở RiskPrediction (khi các tháng trước đổi).
 */
export default function MonthlyHistory({ financial, onFinancial, spend, onSpend, opening, onOpening, currency, autoMap = {} }) {
  const { t, lang } = useLanguage()
  const ft = useFormText()
  const locale = LOCALE[lang] || 'vi-VN'
  const money = (ntd) => formatMoney(fromNtd(Math.abs(ntd), currency), currency, locale)
  const statusOptions = t('options.PAY_STATUS')

  const months = []
  let closing = Number(opening) || 0
  for (let i = 6; i >= 1; i--) {
    const none = Number(financial[`PAY_${i}`]) === -2 && financial[`PAY_${i}`] !== ''
    const open = closing
    const spent = none ? 0 : Number(spend[i]) || 0
    const owed = open + spent
    const cap = Math.max(0, owed)
    const paid = Number(financial[`PAY_AMT${i}`]) || 0
    closing = owed - paid
    // Đang chọn "Không phát sinh giao dịch" nhưng vẫn còn nợ từ tháng trước → trạng thái này chưa hợp lý
    const prev = i < 6 ? financial[`PAY_${i + 1}`] : ''
    const conflict = none && open > EPS
    months.push({ i, none, open, spent, owed, cap, paid, closing, prev, conflict })
  }

  return (
    <fieldset className="customer-form-group">
      <legend>{ft('histTitle')}</legend>
      <p className="month-note">{ft('histNote')}</p>
      <div className="month-top">
        <div className="month-opening">
          <label>{t('fields.LIMIT_BAL')}</label>
          <CurrencyAmountInput
            currency={currency}
            value={financial.LIMIT_BAL}
            min={FIELD_LIMITS.LIMIT_BAL.min}
            max={FIELD_LIMITS.LIMIT_BAL.max}
            onChange={(v) => onFinancial('LIMIT_BAL', v)}
          />
        </div>
        <div className="month-opening">
        <label>{ft('opening')}</label>
        <CurrencyAmountInput currency={currency} value={opening} min={0} max={2000000} onChange={(v) => onOpening(v === '' ? 0 : v)} />
        </div>
      </div>
      <div className="month-grid">
        {months.map((m) => {
          const full = m.cap > EPS && m.paid >= m.cap - EPS
          return (
            <div key={m.i} className="month-card">
              <div className="month-head">
                <b>{ft('month', m.i)}</b>
                <span>{m.i === 6 ? ft('oldest') : m.i === 1 ? ft('newest') : ''}</span>
              </div>

              <label>{ft('status')}</label>
              <select
                value={financial[`PAY_${m.i}`]}
                onChange={(e) => onFinancial(`PAY_${m.i}`, e.target.value === '' ? '' : Number(e.target.value))}
                className={financial[`PAY_${m.i}`] === '' ? 'month-missing' : undefined}
              >
                <option value="">{t('validation.selectPlaceholder')}</option>
                {Object.entries(statusOptions).map(([val, text]) => <option key={val} value={val}>{text}</option>)}
              </select>

              <label>{ft('spend')}</label>
              <CurrencyAmountInput
                currency={currency}
                value={m.none ? 0 : spend[m.i]}
                min={0}
                max={2000000}
                disabled={m.none}
                onChange={(v) => onSpend(m.i, v === '' ? 0 : v)}
              />

              <label>{ft('paid')}</label>
              <CurrencyAmountInput
                currency={currency}
                value={financial[`PAY_AMT${m.i}`]}
                min={0}
                disabled={autoMap[`PAY_AMT${m.i}`] === 'na' || m.cap <= EPS}
                onChange={(v) => onFinancial(`PAY_AMT${m.i}`, v === '' ? '' : Math.min(v, m.cap))}
              />
              <p className="month-hint">
                {autoMap[`PAY_AMT${m.i}`] === 'na'
                  ? ft('hintNa')
                  : m.cap <= EPS ? ft('hintNoDebt')
                    : full ? ft('hintPaidAll', money(m.cap))
                      : ft('hintMax', money(m.cap))}
                {autoMap[`PAY_AMT${m.i}`] === 'auto' && <span className="month-auto">{ft('autoEdit')}</span>}
              </p>

              {m.conflict && (() => {
                const prevLate = m.prev !== '' && Number(m.prev) >= 1
                const nextLate = Math.min(8, Number(m.prev) + 1)
                const pick = (v) => onFinancial(`PAY_${m.i}`, v)
                return (
                  <div className="month-warn" role="alert">
                    {ft('warnHead', money(m.open))}
                    {prevLate ? ft('warnLate', Number(m.prev), nextLate) : ft('warnMin')}
                    <div className="month-warn-actions">
                      {prevLate
                        ? <button type="button" onClick={() => pick(nextLate)}>{ft('pickLate', nextLate)}</button>
                        : <>
                            <button type="button" onClick={() => pick(0)}>{ft('pickMin')}</button>
                            <button type="button" onClick={() => pick(1)}>{ft('pickLate', 1)}</button>
                          </>}
                    </div>
                  </div>
                )
              })()}

              <div className="month-sum">
                <span>{ft('openBal')} <b>{money(m.open)}</b></span>
                <span>{ft('owed')} <b>{money(m.owed)}</b></span>
                <span className={m.closing > EPS ? 'owe' : 'clear'}>{ft('closeBal')} <b>{m.closing > EPS ? money(m.closing) : '0'}</b></span>
              </div>
            </div>
          )
        })}
      </div>
    </fieldset>
  )
}
