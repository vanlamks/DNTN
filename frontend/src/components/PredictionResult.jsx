import RiskBadge from './RiskBadge.jsx'
import { useEffect, useRef, useState } from 'react'
import axiosClient from '../services/axiosClient'
import { useLanguage } from '../context/LanguageContext.jsx'
import { useResultText } from '../i18n/resultText.js'

export default function PredictionResult({ result, autoScroll = false }) {
  const boxRef = useRef(null)
  const { t } = useLanguage()
  const rt = useResultText()
  const [reasons, setReasons] = useState(null)
  const [reasonError, setReasonError] = useState('')
  async function loadReasons(id){
    setReasonError('')
    try { setReasons(await axiosClient.get(`/my-predictions/${id}/reasons`)) }
    catch(e){setReasonError(e.message)}
  }
  useEffect(() => {   // tự tải giải thích khi kết quả đã lưu của tài khoản đăng nhập
    setReasons(null); setReasonError('')
    if (result?.saved && result?.prediction_id && sessionStorage.getItem('credit_access_token')) loadReasons(result.prediction_id)
  }, [result?.prediction_id, result?.saved])
  useEffect(() => {
    if (autoScroll && result && boxRef.current) boxRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [autoScroll, result])
  if (!result) return null
  const { probability_default, credit_score, segment, risk_level, algorithm, model_strategy, saved, prediction_id, probability_default_uci, segment_name, segment_default_rate, segment_share } = result
  // Phân khúc chỉ hiện cho vai trò phân tích (ANALYTICS_VIEW); khách thường không thấy nhãn nhóm của mình.
  const canAnalyze = (() => { try { return JSON.parse(sessionStorage.getItem('credit_permissions') || '[]').includes('ANALYTICS_VIEW') } catch { return false } })()

  // Dịch nhãn mức rủi ro theo con số `level` (1-5) thay vì dùng chuỗi tiếng Việt
  // backend trả về, để đổi ngôn ngữ không phụ thuộc vào backend.
  const riskLabel = t(`riskLevels.${risk_level.level}`)

  const lvl = Math.min(5, Math.max(1, risk_level.level))
  const pdPct = (probability_default * 100).toLocaleString(rt('locale'), { maximumFractionDigits: 1 })

  return (
    <div className="card result" ref={boxRef} style={{ '--lvl': `var(--risk-${lvl})` }}>
      <div className="result-head">
        <h3>{t('result.title')}</h3>
        <RiskBadge level={risk_level.level} label={riskLabel} prefix={t('riskBadgePrefix')} />
      </div>
      <div className="result-main">
        <div>
          <div className="result-lbl">{t('result.pd')}</div>
          <div className="result-num">{pdPct}<small>%</small></div>
        </div>
        <div>
          <div className="result-lbl">{t('result.creditScore')}</div>
          <div className="result-num ink">{Math.round(credit_score)}</div>
        </div>
      </div>
      <div className="risk-scale" role="img" aria-label={`${t('riskBadgePrefix')} ${lvl}/5 — ${riskLabel}`}>
        {[1, 2, 3, 4, 5].map((n) => (
          <div key={n} className={`seg-lvl${n === lvl ? ' on' : ''}`} style={{ '--c': `var(--risk-${n})` }}>
            <i />
            <span>{t(`riskLevels.${n}`)}</span>
          </div>
        ))}
      </div>
      {/* Chỉ nhân viên phân tích/quản trị (ANALYTICS_VIEW) thấy chi tiết kỹ thuật; khách chỉ thấy kết quả. */}
      {canAnalyze && probability_default_uci != null && probability_default_uci !== probability_default && (
        <p className="result-note">{rt('pdAdj', (probability_default_uci * 100).toFixed(1))}</p>
      )}
      {canAnalyze && <p className="result-note">
        {segment >= 0 && (<>{t('result.segment')} <b>{segment_name || segment}</b>{segment_default_rate != null && <>{rt('segHist', (segment_default_rate * 100).toFixed(1), segment_share != null ? (segment_share * 100).toFixed(0) : null)}</>} · </>)}{t('result.model')} {algorithm} ({model_strategy})
      </p>}
      {saved && prediction_id && sessionStorage.getItem('credit_access_token') && (
        <div className="reason-box">
          {reasonError && <p style={{ color: 'var(--danger)' }}>{reasonError}</p>}
          {!reasons && !reasonError && <p className="empty">{rt('analyzing')}</p>}
          {reasons && <>
            {(reasons.risk_up || []).length > 0 && <div className="reason-group up">
              <h4>{rt('reasonUp')}</h4>
              <ul>{reasons.risk_up.map((r, i) => <li key={i}><b>{r.factor}</b><span>{r.advice}</span></li>)}</ul>
            </div>}
            {(reasons.risk_up || []).length === 0 && <p className="reason-ok">{rt('noUp')}</p>}
            {(reasons.risk_down || []).length > 0 && <div className="reason-group down">
              <h4>{rt('reasonDown')}</h4>
              <ul>{reasons.risk_down.map((r, i) => <li key={i}><b>{r.factor}</b><span>{r.note}</span></li>)}</ul>
            </div>}
            <small>{rt('reasonFoot')}</small>
          </>}
        </div>
      )}
      {canAnalyze && (
        <p className={`result-saved ${saved ? 'ok' : 'warn'}`}>
          {saved ? t('result.saved')(prediction_id) : t('result.notSaved')}
        </p>
      )}
    </div>
  )
}
