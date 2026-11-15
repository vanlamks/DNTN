import { useState } from 'react'
import { useFormText } from '../i18n/formText.js'
import { useLanguage } from '../context/LanguageContext.jsx'
import { overdueQuote } from '../utils/overdue.js'
import { FX_SNAPSHOT, convertAmount } from '../utils/exchangeRates.js'

export default function OverdueCalculator({ defaultCurrency = 'VND' }) {
  const ft = useFormText()
  const { lang } = useLanguage()
  const [amount, setAmount] = useState('')
  const [days, setDays] = useState(0)
  const [currency, setCurrency] = useState(defaultCurrency)
  const [confirmed, setConfirmed] = useState(false)
  let quote = null
  try { if (amount !== '') quote = overdueQuote(amount, days) } catch { /* invalid entry */ }
  const fmt = v => Number(v).toLocaleString({ vi: 'vi-VN', en: 'en-US', zh: 'zh-CN' }[lang] || 'vi-VN', {maximumFractionDigits: 2})
  return <details style={{marginTop: 18}}>
  <summary style={{cursor:'pointer',fontWeight:600,color:'#2563eb'}}>{ft('odSummary')}</summary>
  <fieldset className="customer-form-group" style={{marginTop: 8}}>
    <legend>{ft('odLegend')}</legend>
    <p style={{fontSize: 13}}>{ft('odRule')}</p>
    <div className="customer-form-grid">
      <label>{ft('odPrincipalIn')} <input type="number" min="0" step="any" value={amount} onChange={e=>{setAmount(e.target.value);setConfirmed(false)}} /></label>
      <label>{ft('odDays')} <input type="number" min="0" step="1" value={days} onChange={e=>{setDays(e.target.value);setConfirmed(false)}} /></label>
      <label>{ft('odUnit')} <select value={currency} onChange={e=>{setCurrency(e.target.value);setConfirmed(false)}}>{['VND','USD','EUR','NTD'].map(c=><option key={c}>{c}</option>)}</select></label>
    </div>
    {quote && <div style={{background:'#f1f5f9', padding: 12, borderRadius: 8, marginTop: 10}}>
      <p>{ft('odPrincipal')}: <b>{fmt(quote.principal)} {currency}</b> · {ft('odRate')}: <b>{quote.rate*100}%</b></p>
      <p>{ft('odFee')}: <b>{fmt(quote.fee)} {currency}</b> · {ft('odTotal')}: <b>{fmt(quote.total)} {currency}</b></p>
      <p style={{fontSize:12}}>{ft('odFx', fmt(convertAmount(quote.total, currency, 'NTD')), FX_SNAPSHOT.asOf)}</p>
      <label style={{fontSize:12}}><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> {ft('odCheck')}</label>
      {confirmed && <p style={{fontSize:12}}>{ft('odDone')}</p>}
    </div>}
    <p style={{color:'#64748b',fontSize:12}}>{ft('odDisclaimer')}</p>
  </fieldset>
  </details>
}
