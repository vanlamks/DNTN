import { FX_SNAPSHOT, convertAmount } from '../utils/exchangeRates.js'
import { useResultText } from '../i18n/resultText.js'

const loanTypes = ['BANK', 'FINANCE_COMPANY', 'OTHER_LENDER']
const currencies = ['VND','NTD','USD','EUR']
const statuses = ['UNKNOWN', 'ON_TIME', 'LATE']
const emptyLoan = () => ({ lender_type:'BANK', lender_name:'', currency:'VND',
  initial_principal:null, outstanding_principal:0, annual_interest_pct:null,
  original_term_months:null, months_elapsed:null, monthly_payment:null,
  days_past_due:null, missed_payments_6m:null, payment_status:'UNKNOWN',
  evidence_status:'SELF_REPORTED' })
const numberKeys = new Set(['initial_principal','outstanding_principal','annual_interest_pct',
 'original_term_months','months_elapsed','monthly_payment','days_past_due','missed_payments_6m'])
const present = (n, loc = 'vi-VN') => Number(n).toLocaleString(loc, { maximumFractionDigits: 2 })
export function summarizeExternalLoans(loans) {
  const byType = { BANK:0, FINANCE_COMPANY:0, OTHER_LENDER:0 }
  let balance = 0, payment = 0, paymentsKnown = true, lateCount = 0
  for (const loan of loans || []) {
    const b = convertAmount(Number(loan.outstanding_principal || 0), loan.currency || 'VND','NTD')
    balance += b
    byType[loan.lender_type] = (byType[loan.lender_type] || 0) + b
    if (loan.monthly_payment == null) paymentsKnown = false
    else payment += convertAmount(Number(loan.monthly_payment), loan.currency || 'VND','NTD')
    if (loan.days_past_due > 0 || loan.payment_status === 'LATE') lateCount++
  }
  const countTypes=Object.values(byType).filter(x=>x>0).length
  return { balance, payment:paymentsKnown?payment:null, byType, lateCount, countTypes,
    hasMultipleLenderTypes: countTypes>1 }
}
export default function ExternalLoansForm({ value=[], onChange, incomeCurrency='VND', incomeHistory=[], monthlyIncome=null, existingMonthlyDebt=null }){
  const rt = useResultText()
  const loc = rt('locale')
  const loans = value || []
  const update = (idx,key,raw) => onChange(loans.map((v,i)=>i!==idx?v:{...v,[key]:numberKeys.has(key)?(raw===''?null:Number(raw)):raw}))
  const summary = summarizeExternalLoans(loans)
  const incomes = (incomeHistory || []).filter(x=>x!==null && x!==undefined && Number.isFinite(Number(x)))
  const avgIncome = incomes.length>0 ? incomes.reduce((a,b)=>a+Number(b),0)/incomes.length : monthlyIncome
  const incomeNtd = avgIncome!=null ? convertAmount(Number(avgIncome),incomeCurrency,'NTD') : null
  const dti = incomeNtd>0 && summary.payment!=null ? summary.payment/incomeNtd : null
  return <fieldset className="customer-form-group">
    <legend>{rt('loansLegend')}</legend>
    <p style={{fontSize:13,color:'#64748b'}}>{rt('loansIntro')}</p>
    {loans.map((loan,i)=><div key={i} style={{border:'1px solid #cbd5e1',borderRadius:8,padding:12,margin:'12px 0'}}>
      <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',gap:12}}><strong>{rt('loanN', i+1)}</strong><button type="button" onClick={()=>onChange(loans.filter((_,j)=>j!==i))}>{rt('delLoan')}</button></div>
      <div className="customer-form-grid">
        <div className="customer-form-field"><label>{rt('lenderType')}</label><select value={loan.lender_type} onChange={e=>update(i,'lender_type',e.target.value)}>{loanTypes.map((id)=><option key={id} value={id}>{rt('lender'+id)}</option>)}</select></div>
        <div className="customer-form-field"><label>{rt('lenderName')}</label><input maxLength={100} value={loan.lender_name || ''} onChange={e=>update(i,'lender_name',e.target.value)} /></div>
        <div className="customer-form-field"><label>{rt('curUnit')}</label><select value={loan.currency} onChange={e=>update(i,'currency',e.target.value)}>{currencies.map(c=><option key={c}>{c}</option>)}</select></div>
        {[
          ['initial_principal',rt('fInitial')],
          ['outstanding_principal',rt('fOutstanding')],
          ['annual_interest_pct',rt('fRate')],
          ['original_term_months',rt('fTerm')],
          ['months_elapsed',rt('fElapsed')],
          ['monthly_payment',rt('fMonthly')],
          ['days_past_due',rt('fDpd')],
          ['missed_payments_6m',rt('fMissed')],
        ].map(([key,label])=><div key={key} className="customer-form-field"><label>{label}</label><input type="number" min="0" step={['original_term_months','months_elapsed','days_past_due','missed_payments_6m'].includes(key)?'1':'any'} max={key==='missed_payments_6m'?6:undefined} required={key==='outstanding_principal'} value={loan[key]??''} onChange={e=>update(i,key,e.target.value)}/></div>)}
        <div className="customer-form-field"><label>{rt('payHist')}</label><select value={loan.payment_status} onChange={e=>update(i,'payment_status',e.target.value)}>{statuses.map((id)=><option key={id} value={id}>{rt('st'+id)}</option>)}</select></div>
        <div className="customer-form-field"><label>{rt('source')}</label><input value={rt('sourceVal')} disabled /></div>
      </div>
    </div>)}
    <button type="button" onClick={()=>onChange([...loans,emptyLoan()])} disabled={loans.length>=20}>{rt('addLoan')}</button>
    {loans.length>0&&<div style={{background:'#eff6ff',padding:12,borderRadius:8,marginTop:12,fontSize:13}}>
      <strong>{rt('sumTitle')}</strong>
      <p>{rt('sumBal', present(summary.balance, loc), present(summary.byType.BANK, loc), present(summary.byType.FINANCE_COMPANY, loc), present(summary.byType.OTHER_LENDER, loc))}</p>
      <p>{rt('sumPay')}<b>{summary.payment===null?rt('sumMissing'):`${present(summary.payment, loc)} NT$`}</b> · {rt('sumLate')}{summary.lateCount}</p>
      <p>{rt('sumDti')}<b>{dti===null?rt('unknown'):`${(dti*100).toFixed(1)}%`}</b>. {summary.hasMultipleLenderTypes?rt('multi'):''}</p>
      <p style={{color:'#9a3412'}}>{rt('sumWarn')}</p>
      <small>{rt('fxNote', FX_SNAPSHOT.asOf)}</small>
    </div>}
  </fieldset>
}
