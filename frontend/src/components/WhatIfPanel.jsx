import { useLanguage } from '../context/LanguageContext.jsx'
import { fromNtd, formatMoney, formatNtd, getStoredCurrency } from '../utils/exchangeRates.js'

const LOCALE = { vi: 'vi-VN', en: 'en-US', zh: 'zh-CN' }

/**
 * Counterfactual / what-if: "nếu đầu vào khác đi thì PD của model đổi bao nhiêu".
 * Mọi con số do backend tính lại bằng CHÍNH pipeline suy luận; mục tiêu lấy từ dữ liệu
 * (nhóm khách không vỡ nợ). Đây là độ nhạy của model, KHÔNG phải lời khuyên tín dụng.
 */
export default function WhatIfPanel({ explanation }) {
  const { t, lang } = useLanguage()
  const wi = explanation?.what_if
  if (!wi) return null
  const locale = LOCALE[lang] || 'vi-VN'
  const currency = getStoredCurrency()
  const statusLabels = t('options.PAY_STATUS') || {}

  const money = (ntd) => (currency === 'NTD'
    ? formatNtd(ntd, locale)
    : `${formatMoney(fromNtd(ntd, currency), currency, locale)} (${formatNtd(ntd, locale)})`)
  const pdText = (p) => `${(p * 100).toLocaleString(locale, { maximumFractionDigits: 1 })}%`
  const status = (v) => statusLabels[String(Math.round(v))] ?? String(v)

  const describe = (s) => {
    const c = s.changes || []
    const first = c[0]
    switch (s.kind) {
      case 'set_pay_status':
        return t('whatIf.kind.set_pay_status')(s.period, status(first.from), status(first.to))
      case 'pay_full':
        return t('whatIf.kind.pay_full')(s.period, money(first.to))
      case 'raise_payment':
        return t('whatIf.kind.raise_payment')(s.period, money(first.to))
      case 'lower_balance':
        return t('whatIf.kind.lower_balance')(s.period, money(first.to))
      case 'raise_limit':
        return t('whatIf.kind.raise_limit')(money(first.to))
      case 'clear_delays':
        return t('whatIf.kind.clear_delays')((s.meta?.periods || []).join(', '))
      case 'pay_full_recent':
        return t('whatIf.kind.pay_full_recent')((s.meta?.periods || []).join(', '))
      case 'lower_utilization':
        return t('whatIf.kind.lower_utilization')(Math.round((s.meta?.target_util || 0) * 100))
      case 'stop_payment':
        return t('whatIf.kind.stop_payment')(s.period)
      case 'raise_balance':
        return t('whatIf.kind.raise_balance')(s.period, money(first.to))
      default:
        return s.id
    }
  }

  const riskText = (r) => (r ? `${t('whatIf.level')} ${r.level}${r.label ? ` – ${r.label}` : ''}` : '')

  const Row = ({ s, tone }) => {
    const down = s.delta < 0
    const color = down ? '#16a34a' : '#dc2626'
    const levelChanged = s.risk_before && s.risk_after && s.risk_before.level !== s.risk_after.level
    return (
      <li style={{ padding: '8px 0', borderTop: '1px solid #f1f5f9', listStyle: 'none' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
          <span style={{ flex: '1 1 260px' }}>{describe(s)}</span>
          <span style={{ fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }}>
            {pdText(s.pd_before)} → <b>{pdText(s.pd_after)}</b>{' '}
            <b style={{ color }}>({down ? '' : '+'}{(s.delta * 100).toLocaleString(locale, { maximumFractionDigits: 1 })} {t('whatIf.points')})</b>
          </span>
        </div>
        {levelChanged && (
          <div style={{ fontSize: 12, color: tone, marginTop: 2 }}>
            {riskText(s.risk_before)} → {riskText(s.risk_after)}
          </div>
        )}
      </li>
    )
  }

  const improvements = wi.improvements || []
  const stresses = wi.stresses || []
  const path = wi.path || []

  return (
    <div className="card">
      <h3>{t('whatIf.title')}</h3>
      <p style={{ fontSize: 12, color: '#6b7280', marginTop: -6 }}>{t('whatIf.subtitle')}</p>
      <p style={{ fontSize: 13 }}>
        {t('whatIf.current')}: <b>{pdText(wi.pd_current)}</b> ({riskText(wi.risk_current)})
      </p>

      <h4 style={{ margin: '12px 0 4px' }}>▼ {t('whatIf.improvementsTitle')}</h4>
      {improvements.length === 0
        ? <p style={{ fontSize: 13, color: '#64748b' }}>{t('whatIf.none')}</p>
        : <ul style={{ padding: 0, margin: 0 }}>{improvements.map((s) => <Row key={s.id} s={s} tone="#16a34a" />)}</ul>}

      {path.length > 0 && (
        <>
          <h4 style={{ margin: '16px 0 4px' }}>➜ {t('whatIf.pathTitle')}</h4>
          <ol style={{ paddingLeft: 20, margin: 0, fontSize: 13 }}>
            {path.map((p) => (
              <li key={p.step} style={{ padding: '3px 0' }}>
                {describe(p)} — <b>{pdText(p.pd_after)}</b>{' '}
                <span style={{ color: '#16a34a' }}>({(p.cumulative_delta * 100).toLocaleString(locale, { maximumFractionDigits: 1 })} {t('whatIf.points')} {t('whatIf.cumulative')})</span>
              </li>
            ))}
          </ol>
        </>
      )}

      {stresses.length > 0 && (
        <>
          <h4 style={{ margin: '16px 0 4px' }}>▲ {t('whatIf.stressTitle')}</h4>
          <ul style={{ padding: 0, margin: 0 }}>{stresses.map((s) => <Row key={s.id} s={s} tone="#dc2626" />)}</ul>
        </>
      )}

      {explanation.notes?.length > 0 && (
        <details style={{ marginTop: 14, fontSize: 12, color: '#64748b' }}>
          <summary>{t('whatIf.notes')}</summary>
          <ul>{explanation.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
        </details>
      )}
    </div>
  )
}
