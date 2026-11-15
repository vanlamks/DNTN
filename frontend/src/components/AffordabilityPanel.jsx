import { useResultText } from '../i18n/resultText.js'
import { useLanguage } from '../context/LanguageContext.jsx'

const STATUS = { LOW: 'ok', MODERATE: 'warn', HIGH: 'danger', INSUFFICIENT_DATA: '' }
const CHECK = { OK: ['chkOK', 'ok'], WARN: ['chkWARN', 'warn'], HIGH: ['chkHIGH', 'danger'] }
const pct = (v) => (v == null ? '–' : `${(v * 100).toFixed(1)}%`)

export default function AffordabilityPanel({ data, ensemble, detailed = false }) {
  const rt = useResultText()
  const { t: tr } = useLanguage()
  if (!data) return null
  const loc = rt('locale')
  const money = (v) => (v == null ? '–' : `${Number(v).toLocaleString(loc, { maximumFractionDigits: 0 })} ${data.currency}`)
  const stKey = STATUS[data.status] !== undefined ? data.status : 'INSUFFICIENT_DATA'
  const st = { text: rt(`st${stKey}`), cls: STATUS[stKey] }
  const t = data.thresholds || {}
  const rows = [
    [rt('rHousing'), pct(data.ratios.housing), data.checks.housing_ratio, rt('refMax', pct(t.housing_max))],
    [rt('rCar'), pct(data.ratios.car), data.checks.car_ratio, rt('refMax', pct(t.car_max))],
    [rt('rObl'), pct(data.ratios.obligations), data.checks.obligations_ratio, rt('refMax', pct(t.obligation_max))],
    [rt('rDti'), pct(data.ratios.dti), data.checks.dti, rt('refMax', pct(t.debt_max))],
    [rt('rResid'), data.residual_per_member == null ? '—' : `${Math.round(data.residual_per_member).toLocaleString(loc)} ${data.currency}`, data.checks.residual_per_member, rt('refMin')],
    [rt('rRefusals'), data.prior_loan_refusals == null ? '–' : String(data.prior_loan_refusals), data.checks.prior_refusals, rt('refFrom', t.refusals_warn)],
    [rt('rRecent'), data.months_since_last_loan == null ? '–' : String(data.months_since_last_loan), data.checks.recent_loan, rt('refRecent', t.recent_loan_months)],
    [rt('rCv'), pct(data.ratios.income_cv), data.checks.income_volatility, rt('refVol', pct(t.volatility_warn))],
  ]
  const comb = data.combined
  const pc = (v) => (v == null ? '–' : `${(v * 100).toFixed(1)}%`)
  const bd = (data.breakdown || []).filter((b) => b.share > 0)
  return (
    <div className="card">
      <h3 style={{ marginTop: 0 }}>{rt('affTitle')} <span className={`badge ${st.cls}`}>{st.text}</span></h3>
      <p style={{ fontSize: 13, color: 'var(--ink-500)' }}>
        {rt('affIntro1')}<b>{rt('affIntroB')}</b>{rt('affIntro2')}
        {' '}{rt('incBasisLbl')}<b>{money(data.income_basis === 'HỘ_GIA_ĐÌNH' ? data.household_income : data.personal_income)}</b>{data.income_months_used ? rt('incMonths', data.income_months_used) : ''}. {rt('basisLbl')}{data.income_basis === 'HỘ_GIA_ĐÌNH' ? rt('basisHH') : data.income_basis === 'CÁ_NHÂN' ? rt('basisPers') : rt('basisUnk')}.
      </p>
      {ensemble && !detailed && ensemble.used && (
        <p style={{ fontSize: 14 }}>{rt('finalPd1')}<b>{pc(ensemble.pd_final)}</b>{rt('finalPd2', Math.round(ensemble.completeness * 100))}</p>
      )}
      {ensemble && detailed && (
        <div className="card" style={{ marginBottom: 12 }}>
          <b>{rt('ensTitle')}</b>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(150px,1fr))', gap: 10, marginTop: 8, fontSize: 14 }}>
            <div>{rt('pd1')}<br /><b>{pc(ensemble.pd1)}</b></div>
            <div>{rt('pd2')}<br /><b>{ensemble.used ? pc(ensemble.pd2) : '–'}</b></div>
            <div>{rt('pdFinal')}<br /><b style={{ fontSize: 20 }}>{pc(ensemble.pd_final)}</b></div>
            {ensemble.used && <div>{rt('complete')}<br /><b>{Math.round(ensemble.completeness * 100)}%</b></div>}
          </div>
          {ensemble.used && <div style={{ fontSize: 13, marginTop: 6 }}>{rt('shift', `${ensemble.shift_logit >= 0 ? '+' : ''}${ensemble.shift_logit}`, ensemble.weight)}{ensemble.missing?.length > 0 && rt('missingLbl', ensemble.missing.join(', '))}</div>}
          <small style={{ color: 'var(--ink-500)' }}>{ensemble.reason}{ensemble.auc_model2 != null && rt('auc', ensemble.auc_model2.toFixed(3))}</small>
        </div>
      )}
      {comb && (
        <div className={`alert ${comb.bumped ? 'error' : ''}`} style={{ marginBottom: 12 }}>
          <b>{rt('combPd', tr(`riskLevels.${comb.model_level}`), comb.model_level)}</b>
          {' → '}<b>{rt('combAdj', tr(`riskLevels.${comb.adjusted_level}`), comb.adjusted_level)}</b>
          {comb.bumped ? <div style={{ fontSize: 13 }}>{rt('bumped', comb.reasons.join('; '))}</div> : <div style={{ fontSize: 13 }}>{rt('noAdj')}</div>}
          <small style={{ color: 'var(--ink-500)' }}>{comb.note}</small>
        </div>
      )}
      {bd.length > 0 && (
        <div style={{ margin: '8px 0 14px' }}>
          <div style={{ display: 'flex', height: 18, borderRadius: 6, overflow: 'hidden', background: 'var(--ink-100, #e5e7eb)' }}>
            {bd.map((b) => <div key={b.key} title={`${b.label}: ${money(b.amount)}`} style={{ width: `${Math.max(0, Math.min(100, b.share * 100))}%`, background: b.key === 'residual' ? '#16a34a' : undefined, opacity: b.key === 'residual' ? 1 : 0.35 + 0.1 * (bd.indexOf(b) % 6), backgroundColor: b.key === 'residual' ? '#16a34a' : '#2563eb', borderRight: '1px solid #fff' }} />)}
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px 14px', fontSize: 13, marginTop: 6 }}>
            {bd.map((b) => <span key={b.key}>{b.label}: <b>{money(b.amount)}</b> ({pct(b.share)})</span>)}
          </div>
        </div>
      )}
      <table className="data">
        <thead><tr><th>{rt('thInd')}</th><th>{rt('thVal')}</th><th>{rt('thEval')}</th><th>{rt('thRef')}</th></tr></thead>
        <tbody>
          {rows.map(([name, val, chk, ref]) => (
            <tr key={name}><td>{name}</td><td><b>{val}</b></td><td>{chk ? <span className={`badge ${CHECK[chk][1]}`}>{rt(CHECK[chk][0])}</span> : '–'}</td><td style={{ color: 'var(--ink-500)' }}>{ref}</td></tr>
          ))}
        </tbody>
      </table>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(200px,1fr))', gap: 10, marginTop: 12, fontSize: 14 }}>
        <div>{rt('persInc')}: <b>{money(data.personal_income)}</b></div>
        <div>{rt('hhInc')}: <b>{money(data.household_income)}</b></div>
        <div>{rt('housingCost')}: <b>{money(data.housing_cost)}</b></div>
        <div>{rt('debtPay')}: <b>{money(data.debt_payment)}</b></div>
        {data.living_expense != null && <div>{rt('living')}: <b>{money(data.living_expense)}</b></div>}
        <div>{rt('residual')}: <b style={{ color: data.residual_income < 0 ? 'var(--danger)' : undefined }}>{money(data.residual_income)}</b></div>
        {data.residual_per_member != null && <div>{rt('residualPer')}: <b>{money(data.residual_per_member)}</b></div>}
      </div>
      {data.warnings.map((w, i) => <p key={i} className="alert error" style={{ marginBottom: 0 }}>⚠ {w}</p>)}
      {data.missing.length > 0 && <p style={{ fontSize: 13, color: 'var(--ink-500)' }}>{rt('addMore')}{data.missing.join('; ')}.</p>}
      <small style={{ color: 'var(--ink-500)' }}>{data.note}</small>
    </div>
  )
}
