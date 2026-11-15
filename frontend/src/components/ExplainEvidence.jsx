import { useLanguage } from '../context/LanguageContext.jsx'
import { translateShapFeature } from '../utils/shapUtils.js'
import { fromNtd, formatMoney, formatNtd, getStoredCurrency } from '../utils/exchangeRates.js'

const LOCALE = { vi: 'vi-VN', en: 'en-US', zh: 'zh-CN' }
const MONEY = /^(LIMIT_BAL|BILL_AMT[1-6]|PAY_AMT[1-6])$/
const RATIO = /^(UTIL_RATIO_[1-6]|AVG_UTIL_RATIO|PAY_RATIO_[1-5])$/

/**
 * Bằng chứng theo từng đặc trưng: giá trị thật của khách, nằm ở phân vị nào trong dữ liệu, và
 * |SHAP| lớn gấp bao nhiêu lần mức điển hình của đặc trưng đó (relative_impact).
 */
export default function ExplainEvidence({ explanation, topN = 10 }) {
  const { t, lang } = useLanguage()
  const feats = explanation?.features
  if (!feats || feats.length === 0) return null
  const locale = LOCALE[lang] || 'vi-VN'
  const currency = getStoredCurrency()

  const fmtValue = (f) => {
    if (f.value == null) return '—'
    if (MONEY.test(f.feature)) {
      return currency === 'NTD'
        ? formatNtd(f.value, locale)
        : `${formatMoney(fromNtd(f.value, currency), currency, locale)} (${formatNtd(f.value, locale)})`
    }
    if (RATIO.test(f.feature)) return `${(f.value * 100).toLocaleString(locale, { maximumFractionDigits: 0 })}%`
    return f.value.toLocaleString(locale, { maximumFractionDigits: 2 })
  }

  const rows = feats.slice(0, topN)
  return (
    <div className="card">
      <h3>{t('explainPlus.evidenceTitle')}</h3>
      <p style={{ fontSize: 12, color: '#6b7280', marginTop: -6 }}>{t('explainPlus.evidenceSubtitle')}</p>
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13, minWidth: 560 }}>
          <thead>
            <tr style={{ textAlign: 'left', color: '#475569' }}>
              <th style={{ padding: '4px 6px' }}>{t('explainPlus.colFeature')}</th>
              <th style={{ padding: '4px 6px' }}>{t('explainPlus.colValue')}</th>
              <th style={{ padding: '4px 6px' }}>{t('explainPlus.colPercentile')}</th>
              <th style={{ padding: '4px 6px' }}>{t('explainPlus.colImpact')}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((f) => {
              const up = f.shap >= 0
              const x = f.relative_impact != null ? Math.abs(f.relative_impact) : null
              return (
                <tr key={f.feature} style={{ borderTop: '1px solid #f1f5f9' }}>
                  <td style={{ padding: '6px' }}>
                    <span style={{ color: up ? '#dc2626' : '#16a34a' }}>{up ? '▲' : '▼'}</span>{' '}
                    {translateShapFeature(f.feature, t)}
                  </td>
                  <td style={{ padding: '6px' }}>{fmtValue(f)}</td>
                  <td style={{ padding: '6px' }}>
                    {f.percentile != null ? t('explainPlus.percentile')(Math.round(f.percentile)) : '—'}
                  </td>
                  <td style={{ padding: '6px', fontWeight: x != null && x >= 2 ? 700 : 400 }}>
                    {x != null ? t('explainPlus.impactX')(x.toLocaleString(locale, { maximumFractionDigits: 1 }), up) : '—'}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
