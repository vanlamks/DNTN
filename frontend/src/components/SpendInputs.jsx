import { useLanguage } from '../context/LanguageContext.jsx'
import CurrencyAmountInput from './CurrencyAmountInput.jsx'
import { fromNtd, formatMoney } from '../utils/exchangeRates.js'

const LOCALE = { vi: 'vi-VN', en: 'en-US', zh: 'zh-CN' }

/**
 * Nhập CHI TIÊU MỚI từng tháng; DƯ NỢ CUỐI THÁNG (BILL_AMT) do hệ thống tự tính:
 *   dư nợ cuối tháng i = dư nợ cuối tháng i+1 (đầu kỳ) + chi tiêu mới tháng i − số đã trả tháng i
 * Tháng 6 là tháng xa nhất nên đầu kỳ của nó là "dư nợ trước 6 tháng" (mặc định 0).
 * Ví dụ: tiêu 15tr, tháng sau trả 16,5tr -> dư nợ −1,5tr (trả dư, hiển thị là "dư có").
 */
export default function SpendInputs({ financial, spend, onSpend, opening, onOpening, currency }) {
  const { lang } = useLanguage()
  const locale = LOCALE[lang] || 'vi-VN'
  const money = (ntd) => formatMoney(fromNtd(Math.abs(ntd), currency), currency, locale)
  return (
    <>
      <p style={{ fontSize: 12, color: '#475569', margin: '0 0 8px' }}>
        Chỉ cần nhập <b>chi tiêu mới</b> của từng tháng (tháng 1 = gần nhất) và số đã trả ở phần trên. Hệ thống tự tính dư nợ cuối tháng:
        {' '}<i>dư nợ tháng trước + chi tiêu mới − số đã trả</i>. Trả nhiều hơn số nợ thì dư nợ âm (dư có). Lưu ý: chi tiêu tháng 2 thì khoản trả nằm ở ô "Số tiền đã trả — tháng 1" (tháng sau mới trả).
      </p>
      <div className="customer-form-grid">
        {[1, 2, 3, 4, 5, 6].map((i) => {
          const none = Number(financial[`PAY_${i}`]) === -2
          const bill = Number(financial[`BILL_AMT${i}`]) || 0
          return (
            <div key={i} className="customer-form-field">
              <label>Chi tiêu mới — tháng {i} <span style={{ color: '#dc2626' }} aria-hidden="true">*</span></label>
              <CurrencyAmountInput
                currency={currency}
                value={none ? 0 : spend[i]}
                min={0}
                max={2000000}
                disabled={none}
                onChange={(v) => onSpend(i, v === '' ? 0 : v)}
              />
              <p style={{ fontSize: 12, margin: '2px 0 0', color: bill < 0 ? '#2563eb' : bill > 0 ? '#b45309' : '#16a34a' }}>
                Dư nợ cuối tháng {i}: <b>{bill < 0 ? `dư có ${money(bill)}` : bill === 0 ? '0 (không còn nợ)' : money(bill)}</b>
              </p>
              {none && <p style={{ fontSize: 11, color: '#64748b', margin: 0 }}>Không phát sinh giao dịch nên chi tiêu = 0.</p>}
            </div>
          )
        })}
        <div className="customer-form-field">
          <label>Dư nợ còn lại từ trước 6 tháng (nếu có)</label>
          <CurrencyAmountInput currency={currency} value={opening} min={0} max={2000000} onChange={(v) => onOpening(v === '' ? 0 : v)} />
          <p style={{ fontSize: 11, color: '#64748b', margin: '2px 0 0' }}>Mặc định 0. Chỉ nhập nếu đầu tháng 6 bạn đã còn nợ cũ.</p>
        </div>
      </div>
    </>
  )
}
