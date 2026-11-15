import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ResponsiveContainer, BarChart, Bar, Cell, XAxis, YAxis, CartesianGrid, Tooltip, LineChart, Line, ReferenceDot, LabelList,
} from 'recharts'
import { usePredictionContext } from '../context/PredictionContext.jsx'
import { runScenarios } from '../services/scenarioApi'
import { useLanguage } from '../context/LanguageContext.jsx'

// Khách ví dụ (dùng khi chưa dự báo ai) — cùng ví dụ trong schema backend.
const EXAMPLE = {
  LIMIT_BAL: 120000, SEX: 2, EDUCATION: 2, MARRIAGE: 2, AGE: 26,
  PAY_1: -1, PAY_2: 2, PAY_3: 0, PAY_4: 0, PAY_5: 0, PAY_6: 2,
  BILL_AMT1: 2682, BILL_AMT2: 3272, BILL_AMT3: 3455, BILL_AMT4: 3261, BILL_AMT5: 0, BILL_AMT6: 0,
  PAY_AMT1: 0, PAY_AMT2: 1000, PAY_AMT3: 1000, PAY_AMT4: 1000, PAY_AMT5: 0, PAY_AMT6: 2000,
}
const NUM_FIELDS = Object.keys(EXAMPLE)
const COLORS = ['#2563eb', '#16a34a', '#d97706', '#9333ea']
const MAX_SCEN = 4

const SLIDERS = [
  { key: 'pay_amt_factor', min: 0, max: 2, step: 0.1, neutral: 1, fmt: (v) => `${Math.round(v * 100)}%` },
  { key: 'bill_factor', min: 0.5, max: 2, step: 0.1, neutral: 1, fmt: (v) => `${Math.round(v * 100)}%` },
  { key: 'limit_factor', min: 0.5, max: 2, step: 0.1, neutral: 1, fmt: (v) => `${Math.round(v * 100)}%` },
  { key: 'delay_shift', min: -3, max: 5, step: 1, neutral: 0, fmt: (v) => (v > 0 ? `+${v}` : `${v}`) },
]
const PRESETS = [
  { id: 'halfIncome', adjust: { pay_amt_factor: 0.5 } },
  { id: 'spend30', adjust: { bill_factor: 1.3 } },
  { id: 'delay1', adjust: { delay_shift: 1 } },
  { id: 'payDouble', adjust: { pay_amt_factor: 2 } },
  { id: 'spendCut20', adjust: { bill_factor: 0.8 } },
  { id: 'payMore50', adjust: { pay_amt_factor: 1.5 } },
  { id: 'limitUp', adjust: { limit_factor: 1.5 } },
  { id: 'delay3', adjust: { delay_shift: 3 } },
  { id: 'early1', adjust: { delay_shift: -1 } },
  { id: 'worst', adjust: { pay_amt_factor: 0.5, bill_factor: 1.3, delay_shift: 1 } },
  { id: 'best', adjust: { pay_amt_factor: 1.5, bill_factor: 0.8 } },
]
const SWEEPS = {
  PAY_1: { values: [-1, 0, 1, 2, 3, 4, 5, 6, 7, 8], fmt: (v) => String(v) },
  delay_shift: { values: [-2, -1, 0, 1, 2, 3, 4, 5], fmt: (v) => (v > 0 ? `+${v}` : String(v)) },
  pay_amt_factor: { values: [0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2], fmt: (v) => `${Math.round(v * 100)}%` },
  bill_factor: { values: [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2], fmt: (v) => `${Math.round(v * 100)}%` },
  limit_factor: { values: [0.5, 0.75, 1, 1.25, 1.5, 2], fmt: (v) => `${Math.round(v * 100)}%` },
  AGE: { values: [20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70], fmt: (v) => String(v) },
}
const PAY_STATUS = {
  '-2': 'Không dùng thẻ', '-1': 'Trả đủ đúng hạn', 0: 'Trả tối thiểu / còn dư nợ',
  1: 'Trễ 1 tháng', 2: 'Trễ 2 tháng', 3: 'Trễ 3 tháng', 4: 'Trễ 4 tháng', 5: 'Trễ 5 tháng', 6: 'Trễ 6 tháng', 7: 'Trễ 7 tháng', 8: 'Trễ 8 tháng', 9: 'Trễ 9 tháng',
}
const payLabel = (v) => PAY_STATUS[String(v)] ?? String(v)
const SLIDER_HINT = {
  pay_amt_factor: 'Số tiền bạn trả cho thẻ mỗi tháng. Trả nhiều hơn thì dư nợ giảm.',
  bill_factor: 'Số tiền bạn quẹt thẻ mỗi tháng. Chi nhiều hơn thì dư nợ tăng.',
  limit_factor: 'Hạn mức cao hơn thì phần trăm bạn đang dùng của hạn mức thấp đi.',
  delay_shift: 'Số tháng trễ hạn cộng thêm vào mỗi kỳ. 0 là giữ nguyên; số âm là trả sớm hơn hiện tại.',
}
// Diễn giải giá trị thanh trượt bằng lời để người không chuyên hiểu ngay
function plainSlider(key, v) {
  if (key === 'pay_amt_factor') return v === 1 ? 'Giữ nguyên' : v === 0 ? 'Không trả đồng nào' : v < 1 ? `Trả ít đi ${Math.round((1 - v) * 100)}%` : `Trả nhiều hơn ${Math.round((v - 1) * 100)}%`
  if (key === 'bill_factor') return v === 1 ? 'Giữ nguyên' : v < 1 ? `Chi tiêu giảm ${Math.round((1 - v) * 100)}%` : `Chi tiêu tăng ${Math.round((v - 1) * 100)}%`
  if (key === 'limit_factor') return v === 1 ? 'Giữ nguyên' : v < 1 ? `Hạn mức giảm ${Math.round((1 - v) * 100)}%` : `Hạn mức tăng ${Math.round((v - 1) * 100)}%`
  if (key === 'delay_shift') return v === 0 ? 'Giữ nguyên' : v > 0 ? `Trễ thêm ${v} kỳ` : `Trả sớm hơn ${-v} kỳ`
  return ''
}
const PAY1_NOTE = '−2: không dùng thẻ · −1: trả đủ đúng hạn · 0: trả một phần · 1 trở lên: trễ hạn số tháng đó'
// Câu kết luận cho từng kịch bản
function verdict(name, r) {
  const d = r.delta_pd * 100
  const from = pct(r.base_pd ?? 0)
  if (Math.abs(d) < 0.05) return { tone: 'flat', text: `Với tình huống này, khả năng vỡ nợ gần như không đổi (${pct(r.result.pd)}).` }
  const up = d > 0
  return { tone: up ? 'up' : 'down', text: `Khả năng vỡ nợ ${up ? 'tăng' : 'giảm'} ${Math.abs(d).toFixed(1)} điểm phần trăm, còn ${pct(r.result.pd)}.` }
}
const pct = (p) => `${(p * 100).toFixed(1)}%`
const pts = (d, unit) => `${d > 0 ? '+' : ''}${(d * 100).toFixed(1)} ${unit}`

function emptyScenario(i, t) {
  return { name: t('scenario.scenarioName')(String.fromCharCode(65 + i)), adjust: {}, pay1: '', age: '' }
}
function toSpec(s) {
  const adjust = {}
  for (const sl of SLIDERS) if (s.adjust[sl.key] != null && s.adjust[sl.key] !== sl.neutral) adjust[sl.key] = s.adjust[sl.key]
  const overrides = {}
  if (s.pay1 !== '') overrides.PAY_1 = Number(s.pay1)
  if (s.age !== '' && Number(s.age) > 0) overrides.AGE = Number(s.age)
  return { name: s.name, adjust, overrides }
}

export default function Scenario() {
  const { t } = useLanguage()
  const { lastCustomerInput, lastApplicantContext } = usePredictionContext()
  const [useExample, setUseExample] = useState(false)
  const base = useMemo(() => {
    const src = lastCustomerInput || (useExample ? EXAMPLE : null)
    if (!src) return null
    const b = {}
    for (const k of NUM_FIELDS) b[k] = Number(src[k]) || 0
    return b
  }, [lastCustomerInput, useExample])

  const [scenarios, setScenarios] = useState(() => [emptyScenario(0, t)])
  const [sweepVar, setSweepVar] = useState('PAY_1')
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)
  const reqId = useRef(0)

  // Bỏ các điểm quét làm giá trị ra ngoài khoảng hợp lệ của mô hình (vd. hạn mức × 2 vượt trần).
  const sweepValues = useMemo(() => {
    if (!base) return []
    const all = SWEEPS[sweepVar].values
    const ok = (v) => {
      if (sweepVar === 'limit_factor') { const x = base.LIMIT_BAL * v; return x >= 1000 && x <= 1e6 }
      if (sweepVar === 'bill_factor') return [1, 2, 3, 4, 5, 6].every((i) => Math.abs(base[`BILL_AMT${i}`] * v) <= 1e6 && base[`BILL_AMT${i}`] * v <= 2e6)
      if (sweepVar === 'pay_amt_factor') return [1, 2, 3, 4, 5, 6].every((i) => base[`PAY_AMT${i}`] * v <= 2e6)
      return true
    }
    return all.filter(ok)
  }, [base, sweepVar])

  useEffect(() => {
    if (!base) return undefined
    const id = ++reqId.current
    const timer = setTimeout(async () => {
      setLoading(true)
      try {
        const res = await runScenarios(base, scenarios.map(toSpec), sweepValues.length >= 2 ? { variable: sweepVar, values: sweepValues } : null, lastCustomerInput ? lastApplicantContext : null)
        if (id === reqId.current) { setData(res); setError(null) }
      } catch (e) {
        if (id === reqId.current) setError(e.message)
      } finally {
        if (id === reqId.current) setLoading(false)
      }
    }, 450)
    return () => clearTimeout(timer)
  }, [base, scenarios, sweepVar, sweepValues, lastApplicantContext, lastCustomerInput])

  const update = (i, patch) => setScenarios((arr) => arr.map((s, j) => (j === i ? { ...s, ...patch } : s)))
  const setAdjust = (i, key, v) => setScenarios((arr) => arr.map((s, j) => (j === i ? { ...s, adjust: { ...s.adjust, [key]: v } } : s)))

  if (!base) {
    return (
      <div>
        <h1 className="page-title">{t('scenario.title')}</h1>
        <div className="card">
          <p>{t('scenario.noBase')} <Link to="/predict">{t('scenario.goPredict')}</Link></p>
          <button type="button" className="btn" onClick={() => setUseExample(true)}>{t('scenario.useExample')}</button>
        </div>
      </div>
    )
  }

  const chartRows = data ? [
    { name: t('scenario.current'), pd: data.base.pd * 100, color: '#64748b' },
    ...data.scenarios.map((s, i) => ({ name: s.name, pd: s.result.pd * 100, color: COLORS[i % COLORS.length] })),
  ] : []
  const sweepRows = data?.sweep?.points.map((p) => ({ x: SWEEPS[sweepVar].fmt(p.value), raw: p.value, pd: p.pd * 100 })) || []
  const baseNeutral = { PAY_1: base.PAY_1, delay_shift: 0, pay_amt_factor: 1, bill_factor: 1, limit_factor: 1, AGE: base.AGE }[sweepVar]
  const basePoint = sweepRows.find((r) => r.raw === baseNeutral)

  return (
    <div>
      <h1 className="page-title">{t('scenario.title')}</h1>
      <p className="page-sub">Thử đặt ra các tình huống “nếu… thì sao?” cho thẻ tín dụng của bạn.</p>


      <div className="card scn-now" style={{ '--lvl': data ? `var(--risk-${data.base.level})` : undefined }}>
        <div>
          <div className="meta">{t('scenario.current')}{loading && ` · ${t('scenario.calculating')}`}</div>
          <div className="big">{data ? pct(data.base.pd) : '…'}</div>
          <div className="meta">khả năng vỡ nợ hiện tại của bạn</div>
        </div>
        {data && (
          <div className="meta">
            <b>{t('scenario.levelWord')(data.base.level, data.base.label)}</b><br />
            {t('scenario.scoreWord')} {data.base.score}
          </div>
        )}
        {error && <div className="alert error" style={{ margin: 0, flex: '1 1 260px' }}>{error}</div>}
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
        <div style={{ flex: '1 1 640px', minWidth: 0 }}>
        <div className="scn-toolbar">
          <h3 style={{ margin: 0 }}>Kịch bản của bạn <span className="scn-count">({scenarios.length}/{MAX_SCEN})</span></h3>
          <button type="button" className="btn scn-add-top" disabled={scenarios.length >= MAX_SCEN}
            onClick={() => setScenarios((a) => [...a, emptyScenario(a.length, t)])}>+ Thêm kịch bản để so sánh</button>
        </div>

        <div className="scn-grid">
          {scenarios.map((s, i) => {
            const r = data?.scenarios[i]
            return (
              <div className="card scn-card" key={i} style={{ '--c': COLORS[i % COLORS.length] }}>
                <div className="scn-head">
                  <input className="scn-name" value={s.name} maxLength={60} onChange={(e) => update(i, { name: e.target.value })} aria-label={t('scenario.nameAria')} />
                  <div className="scn-presets">
                    <span className="scn-hint" style={{ alignSelf: 'center' }}>Tình huống mẫu:</span>
                    {PRESETS.map((p) => (
                      <button key={p.id} type="button" className="btn"
                        onClick={() => update(i, { adjust: p.adjust, name: t(`scenario.presets.${p.id}`) })}>{t(`scenario.presets.${p.id}`)}</button>
                    ))}
                  </div>
                  {scenarios.length > 1 && <button type="button" className="btn" onClick={() => setScenarios((a) => a.filter((_, j) => j !== i))}>{t('scenario.remove')}</button>}
                </div>
                <div className="scn-body">
                  <div className="scn-inputs">
                    <div className="scn-sliders">
                      {SLIDERS.map((sl) => {
                        const v = s.adjust[sl.key] ?? sl.neutral
                        return (
                          <label key={sl.key} className="scn-slider">
                            <span className="row"><span>{t(`scenario.sliders.${sl.key}`)}</span><b>{plainSlider(sl.key, v)}</b></span>
                            <input type="range" min={sl.min} max={sl.max} step={sl.step} value={v}
                              onChange={(e) => setAdjust(i, sl.key, Number(e.target.value))} />
                            <small className="scn-hint">{SLIDER_HINT[sl.key]}</small>
                          </label>
                        )
                      })}
                    </div>
                    <div className="scn-extra">
                      <label>Tình trạng trả nợ kỳ gần nhất
                        <select value={s.pay1} onChange={(e) => update(i, { pay1: e.target.value })}>
                          <option value="">Giữ nguyên ({payLabel(base.PAY_1)})</option>
                          {[-2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((v) => <option key={v} value={v}>{payLabel(v)}</option>)}
                        </select>
                      </label>
                      <label>{t('scenario.age')}
                        <input type="number" min={18} max={75} placeholder={t('scenario.keep')(base.AGE)} value={s.age}
                          onChange={(e) => update(i, { age: e.target.value })} />
                      </label>
                      <small className="scn-hint">{PAY1_NOTE}</small>
                    </div>
                  </div>
                  <div className="scn-result">
                    {r ? (
                      <div className="scn-out">
                        <div className="scn-out-label">Khả năng vỡ nợ theo kịch bản này</div>
                        <span className="pd" style={{ color: `var(--risk-${r.result.level})` }}>{pct(r.result.pd)}</span>
                        <span className={`delta ${r.delta_pd > 0 ? 'up' : r.delta_pd < 0 ? 'down' : 'flat'}`}>{pts(r.delta_pd, t('scenario.pointsUnit'))}</span>
                        <small>
                          {t('scenario.scoreWord')} {r.result.score} ({r.delta_score > 0 ? '+' : ''}{r.delta_score})
                          {r.level_changed && ` · ${t('scenario.levelChanged')(data.base.level, r.result.level)}`}
                        </small>
                    {(() => { const v = verdict(s.name, { ...r, base_pd: data.base.pd }); return <p className={`scn-verdict ${v.tone}`}>{v.text}{r.level_changed ? ` Mức rủi ro đổi từ ${data.base.level} sang ${r.result.level} (thang 1 đến 5, càng cao càng rủi ro).` : ''}</p> })()}
                      </div>
                    ) : <div className="scn-out"><small>{loading ? t('scenario.calculating') : '…'}</small></div>}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
        </div>
        <aside className="card scn-gloss" style={{ flex: '0 1 270px', minWidth: 230, alignSelf: 'flex-start', position: 'sticky', top: 12, margin: 0 }}>
          <h3 style={{ marginTop: 0, fontSize: 15 }}>Giải thích các từ thường gặp</h3>
          <dl style={{ gridTemplateColumns: '1fr', gap: '2px 0', margin: 0 }}>
            <dt>Khả năng vỡ nợ (PD)</dt><dd style={{ marginBottom: 8 }}>Xác suất mô hình ước lượng bạn không trả được nợ thẻ trong thời gian tới. Ví dụ 16% nghĩa là trong 100 hồ sơ giống bạn, khoảng 16 hồ sơ vỡ nợ.</dd>
            <dt>Điểm %</dt><dd style={{ marginBottom: 8 }}>Hiệu số giữa hai tỷ lệ: từ 16% lên 20% là tăng 4 điểm %.</dd>
            <dt>Mức rủi ro 1 đến 5</dt><dd style={{ marginBottom: 8 }}>Cách chia PD thành 5 nhóm cho dễ nhìn: 1 là thấp nhất, 5 là cao nhất.</dd>
            <dt>Điểm tín dụng</dt><dd style={{ marginBottom: 8 }}>Cùng ước lượng đó, quy đổi sang thang điểm. Điểm càng cao thì rủi ro càng thấp.</dd>
            <dt>Kỳ</dt><dd style={{ marginBottom: 8 }}>Mỗi kỳ là một tháng sao kê. Hệ thống xem 6 tháng gần nhất.</dd>
            <dt>Dư nợ</dt><dd style={{ marginBottom: 8 }}>Số tiền bạn còn nợ trên thẻ ở cuối kỳ sao kê.</dd>
            <dt>Hạn mức</dt><dd style={{ margin: 0 }}>Số tiền tối đa ngân hàng cho phép bạn chi tiêu bằng thẻ.</dd>
          </dl>
        </aside>
      </div>

      {data && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>{t('scenario.compareTitle')}</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={chartRows}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis unit="%" />
              <Tooltip formatter={(v) => `${Number(v).toFixed(1)}%`} />
              <Bar dataKey="pd" name="PD" isAnimationActive={false}>
                {chartRows.map((r) => <Cell key={r.name} fill={r.color} />)}
                <LabelList dataKey="pd" position="top" formatter={(v) => `${Number(v).toFixed(1)}%`} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Thử đổi MỘT yếu tố: rủi ro thay đổi thế nào?</h3>
        <p className="scn-hint" style={{ marginTop: 0 }}>Biểu đồ cho thấy khả năng vỡ nợ khi chỉ thay đổi yếu tố bạn chọn, mọi thứ khác giữ nguyên. Đường đi lên nghĩa là rủi ro tăng, đi xuống là rủi ro giảm. Chấm xám “hiện tại” là tình trạng của bạn bây giờ.</p>
        <label className="scn-sweep-pick">{t('scenario.sweepVar')}
          <select value={sweepVar} onChange={(e) => setSweepVar(e.target.value)}>
            {Object.keys(SWEEPS).map((k) => <option key={k} value={k}>{t(`scenario.sweepLabels.${k}`)}</option>)}
          </select>
        </label>
        {sweepVar === 'PAY_1' && <small className="scn-hint" style={{ marginBottom: 6 }}>Trục ngang: {PAY1_NOTE}</small>}
        {sweepRows.length > 0 && (
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={sweepRows} margin={{ top: 16, right: 16 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="x" />
              <YAxis unit="%" />
              <Tooltip formatter={(v) => `${Number(v).toFixed(1)}%`} />
              <Line type="linear" dataKey="pd" name="PD" stroke="#2563eb" strokeWidth={2} isAnimationActive={false} />
              {basePoint && <ReferenceDot x={basePoint.x} y={basePoint.pd} r={7} fill="#64748b" stroke="none" label={{ value: t('scenario.nowMark'), position: 'top' }} />}
            </LineChart>
          </ResponsiveContainer>
        )}
        {sweepRows.length > 0 && (() => {
          const lo = sweepRows.reduce((a, b) => (b.pd < a.pd ? b : a)); const hi = sweepRows.reduce((a, b) => (b.pd > a.pd ? b : a))
          return <p className="scn-verdict flat">Trong các mức đã thử, rủi ro thấp nhất khi <b>{sweepVar === 'PAY_1' ? payLabel(lo.raw) : lo.x}</b> ({lo.pd.toFixed(1)}%) và cao nhất khi <b>{sweepVar === 'PAY_1' ? payLabel(hi.raw) : hi.x}</b> ({hi.pd.toFixed(1)}%).</p>
        })()}
        <p className="scn-hint" style={{ marginBottom: 0 }}>
          Lưu ý khi đọc: đường có thể không tăng đều. Mô hình học từ dữ liệu thẻ tín dụng thật ở Đài Loan năm 2005 nên phản ánh thói quen trong dữ liệu đó, không phải quan hệ nguyên nhân – kết quả. Khi đổi số tiền trả hoặc chi tiêu, dư nợ các tháng tự đổi theo (trả ít hơn thì dư nợ cao hơn). Mô hình nhạy nhất với việc trả đúng hạn, nên chỉ đổi số tiền thường làm tỷ lệ thay đổi ít.
        </p>
      </div>

    </div>
  )
}
