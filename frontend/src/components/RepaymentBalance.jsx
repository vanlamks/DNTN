import { useLanguage } from '../context/LanguageContext.jsx'
import { fromNtd, formatMoney, formatNtd } from '../utils/exchangeRates.js'
import { computeAllRepayments, summarizeRepayments, repaymentWarnings } from '../utils/repayment.js'

const LOCALE = { vi: 'vi-VN', en: 'en-US', zh: 'zh-CN' }

/**
 * Bảng TỰ TÍNH tiền thừa / thiếu nợ từng kỳ từ số liệu đã nhập (xem utils/repayment.js).
 * Số tiền hiện theo đơn vị người dùng đang chọn; bên dưới mỗi số là NT$ chính xác.
 * Chỉ hiển thị, không ghi đè dữ liệu form.
 */
export default function RepaymentBalance({ financial, currency, showWarnings = true }) {
  const { t, lang } = useLanguage()
  const locale = LOCALE[lang] || 'vi-VN'
  const rows = computeAllRepayments(financial)
  const sum = summarizeRepayments(rows)
  const warnings = showWarnings ? repaymentWarnings(financial) : []

  // 1 ô tiền: số theo đơn vị đang chọn + dòng NT$ nhỏ bên dưới (nếu đơn vị khác NT$).
  const Money = ({ ntd, strong = false, color }) => {
    if (ntd === null || ntd === undefined) return <span style={{ color: '#94a3b8' }}>—</span>
    return (
      <span style={{ color }}>
        <span style={{ fontWeight: strong ? 700 : 400 }}>{formatMoney(fromNtd(ntd, currency), currency, locale)}</span>
        {currency !== 'NTD' && (
          <small style={{ display: 'block', color: '#94a3b8', fontSize: 11 }}>{formatNtd(ntd, locale)}</small>
        )}
      </span>
    )
  }

  const stateCell = (r) => {
    if (r.state === 'unknown') return <span style={{ color: '#94a3b8', fontSize: 12 }}>{t('repayment.noOpening')}</span>
    if (r.state === 'even') return <b style={{ color: '#16a34a' }}>{t('repayment.even')}</b>
    if (r.state === 'shortfall') {
      return <span><b style={{ color: '#dc2626' }}>{t('repayment.shortfall')}</b> <Money ntd={r.shortfall} strong color="#dc2626" /></span>
    }
    return <span><b style={{ color: '#2563eb' }}>{t('repayment.surplus')}</b> <Money ntd={r.surplus} strong color="#2563eb" />
      <small style={{ display: 'block', color: '#64748b', fontSize: 11 }}>Trả nhiều hơn nợ đầu kỳ. Chi tiêu tháng {r.period + 1} thì khoản trả nằm ở tháng {r.period}; nếu nhập nhầm tháng, chuyển sang ô "đã trả" của tháng sau.</small></span>
  }

  const netLabel = sum.net > 0.5 ? t('repayment.netShort') : sum.net < -0.5 ? t('repayment.netSurplus') : t('repayment.netEven')

  return (
    <fieldset className="customer-form-group" style={{ marginTop: 12 }}>
      <legend>{t('repayment.title')}</legend>
      <p style={{ fontSize: 12, color: '#64748b', margin: '0 0 8px' }}>{t('repayment.intro')}</p>
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13, minWidth: 640 }}>
          <thead>
            <tr style={{ textAlign: 'left', color: '#475569' }}>
              <th style={{ padding: '4px 6px' }} />
              <th style={{ padding: '4px 6px' }}>{t('repayment.colOpening')}</th>
              <th style={{ padding: '4px 6px' }}>{t('repayment.colPaid')}</th>
              <th style={{ padding: '4px 6px' }}>{t('repayment.colBalance')}</th>
              <th style={{ padding: '4px 6px' }}>{t('repayment.colNew')}</th>
              <th style={{ padding: '4px 6px' }}>{t('repayment.colClosing')}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.period} style={{ borderTop: '1px solid #e2e8f0', verticalAlign: 'top' }}>
                <td style={{ padding: '6px', whiteSpace: 'nowrap', fontWeight: 600 }}>{t('repayment.period')(r.period)}</td>
                <td style={{ padding: '6px' }}><Money ntd={r.opening} /></td>
                <td style={{ padding: '6px' }}><Money ntd={r.paid} /></td>
                <td style={{ padding: '6px' }}>{stateCell(r)}</td>
                <td style={{ padding: '6px' }}>
                  <Money ntd={r.newCharges === null ? null : Math.max(0, r.newCharges)} />
                </td>
                <td style={{ padding: '6px' }}><Money ntd={r.closing} /></td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr style={{ borderTop: '2px solid #cbd5e1' }}>
              <td style={{ padding: '6px', fontWeight: 700 }} colSpan={3}>
                {t('repayment.totalShortfall')}: <Money ntd={sum.totalShortfall} strong color="#dc2626" />
              </td>
              <td style={{ padding: '6px' }} colSpan={3}>
                {t('repayment.totalSurplus')}: <Money ntd={sum.totalSurplus} strong color="#2563eb" />
                <span style={{ display: 'block', marginTop: 4, fontSize: 12, color: '#475569' }}>
                  {t('repayment.net')}: <b>{netLabel}</b> ({formatMoney(fromNtd(Math.abs(sum.net), currency), currency, locale)})
                </span>
              </td>
            </tr>
          </tfoot>
        </table>
      </div>
      {warnings.length > 0 && (
        <div className="form-warnings" style={{ marginTop: 8 }}>
          {warnings.map((w, i) => <p key={i} style={{ margin: '2px 0', fontSize: 12, color: '#92400e' }}>ⓘ {t(`repayment.warn.${w.code}`)(w.period)}</p>)}
        </div>
      )}
    </fieldset>
  )
}
