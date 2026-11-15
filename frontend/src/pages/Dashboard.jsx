import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, LineChart, Line, CartesianGrid, Cell } from 'recharts'
import axiosClient from '../services/axiosClient'
import { useAuth } from '../auth/AuthContext.jsx'

const RISK = ['#16a34a', '#65a30d', '#d97706', '#ea580c', '#dc2626']
const pct = (v) => (v == null ? '–' : `${(v * 100).toFixed(1)}%`)
const num = (v) => (v == null ? 'ẩn' : v.toLocaleString())

function Kpi({ label, value, hint, delta, good }) {
  // delta: { text, dir: 1 tăng | -1 giảm | 0 }, good: true nếu "tăng là tốt"; null = không tô màu
  const tone = !delta || delta.dir === 0 || good == null ? 'flat' : (delta.dir > 0) === good ? 'down' : 'up'
  return (
    <div className="kpi">
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      <div className="kpi-foot">
        {delta && <><span className={`delta ${tone}`}>{delta.dir > 0 ? '▲' : delta.dir < 0 ? '▼' : '–'} {delta.text}</span><span>so với kỳ trước</span></>}
        {hint && <span style={{ flexBasis: delta ? '100%' : 'auto' }}>{hint}</span>}
      </div>
    </div>
  )
}

const dirOf = (x) => (x > 1e-9 ? 1 : x < -1e-9 ? -1 : 0)
const countDelta = (cur, prev) => (prev ? { dir: dirOf(cur - prev), text: `${Math.abs(((cur - prev) / prev) * 100).toFixed(0)}%` } : null)
const pointDelta = (cur, prev) => (cur != null && prev != null ? { dir: dirOf(cur - prev), text: `${Math.abs((cur - prev) * 100).toFixed(1)} điểm %` } : null)
const isoDay = (d) => d.toISOString().slice(0, 10)
const fmtDay = (iso) => (iso ? iso.split('-').reverse().join('/') : '')

const TABS = [['overview', 'Tổng quan'], ['risk', 'Mức rủi ro'], ['segment', 'Phân khúc']]

function Report({ isAdmin }) {
  const [preset, setPreset] = useState(30)          // 7 | 30 | 90 | 'custom'
  const [range, setRange] = useState({ from: '', to: '' })
  const [draft, setDraft] = useState({ from: isoDay(new Date(Date.now() - 29 * 864e5)), to: isoDay(new Date()) })
  const [tab, setTab] = useState('overview')
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const today = isoDay(new Date())
  const rangeErr = preset === 'custom' && draft.from && draft.to && draft.from > draft.to ? 'Ngày bắt đầu phải trước ngày kết thúc.' : ''

  useEffect(() => {
    setErr('')
    const params = preset === 'custom' ? { date_from: range.from, date_to: range.to } : { days: preset }
    if (preset === 'custom' && (!range.from || !range.to)) return undefined
    let live = true
    axiosClient.get('/operations/overview', { params }).then((r) => { if (live) setD(r) })
      .catch((e) => { if (live) setErr(e.message || 'Không tải được báo cáo') })
    return () => { live = false }
  }, [preset, range])

  const applyCustom = () => { if (!rangeErr && draft.from && draft.to) { setPreset('custom'); setRange(draft) } }

  const toolbar = (
    <div className="toolbar">
      <div className="seg" role="group" aria-label="Khoảng thời gian">
        {[7, 30, 90].map((n) => (
          <button key={n} type="button" className={preset === n ? 'on' : ''} onClick={() => setPreset(n)}>{n} ngày</button>
        ))}
        <button type="button" className={preset === 'custom' ? 'on' : ''} onClick={() => setPreset('custom')}>Tuỳ chọn</button>
      </div>
      {preset === 'custom' && (
        <div className="range">
          <label>Từ<input type="date" value={draft.from} max={draft.to || today} onChange={(e) => setDraft({ ...draft, from: e.target.value })} /></label>
          <label>Đến<input type="date" value={draft.to} min={draft.from} max={today} onChange={(e) => setDraft({ ...draft, to: e.target.value })} /></label>
          <button type="button" className="primary" onClick={applyCustom} disabled={!!rangeErr || !draft.from || !draft.to}>Áp dụng</button>
        </div>
      )}
      {d && <span className="range-label">{fmtDay(d.date_from)} – {fmtDay(d.date_to)}</span>}
      {rangeErr && <span className="alert error" style={{ margin: 0, padding: '4px 10px' }}>{rangeErr}</span>}
    </div>
  )
  if (err) return <>{toolbar}<div className="alert error">{err}</div></>
  if (!d) return <>{toolbar}<p className="empty">Đang tải báo cáo...</p></>

  const hiddenAny = d.by_level.some((x) => x.count == null) || d.by_segment.some((x) => x.count == null)
  const level = [1, 2, 3, 4, 5].map((lv) => {
    const row = d.by_level.find((x) => x.level === lv)
    return { name: `Mức ${lv}`, count: row?.count ?? 0, hidden: row && row.count == null, level: lv }
  })
  const seg = d.by_segment.map((x) => ({ name: x.name || `Phân khúc ${x.segment}`, count: x.count ?? 0, hidden: x.count == null, pd: x.mean_pd }))
  const segTotal = seg.reduce((a, x) => a + x.count, 0)
  const trend = d.trend.map((x) => ({ date: x.date.slice(5).split('-').reverse().join('/'), count: x.count ?? 0 }))
  const empty = d.recent === 0

  return (
    <>
      {toolbar}
      {empty && <div className="alert" style={{ background: '#fff', border: '1px dashed var(--line)', color: 'var(--ink-500)' }}>Chưa có dự báo nào trong khoảng này. Thử chọn khoảng dài hơn.</div>}
      {(hiddenAny || d.mean_pd == null) && d.recent > 0 && (
        <div className="alert" style={{ background: '#fffbeb', border: '1px solid #fde68a', color: '#78350f' }}>
          Một số nhóm dưới <b>{d.min_cell ?? 5}</b> hồ sơ bị ẩn để bảo vệ riêng tư (khoảng này có {d.recent} lượt).
          Khi thử nghiệm với ít dữ liệu, đặt <code>DASHBOARD_MIN_CELL=1</code> trong <code>.env</code> rồi khởi động lại backend.
        </div>
      )}
      <div className="kpis">
        <Kpi label="Lượt dự báo" value={d.recent.toLocaleString('vi-VN')} delta={countDelta(d.recent, d.previous?.count)} hint={`tổng ${d.total.toLocaleString('vi-VN')}`} good={null} />
        <Kpi label="PD trung bình" value={pct(d.mean_pd)} delta={pointDelta(d.mean_pd, d.previous?.mean_pd)} good={false} />
        <Kpi label="Rủi ro cao (mức 4–5)" value={pct(d.high_risk_share)} delta={pointDelta(d.high_risk_share, d.previous?.high_risk_share)} good={false} />
        {isAdmin && d.accounts && <Kpi label="Tài khoản hoạt động" value={`${d.accounts.active}/${d.accounts.users}`} hint={`${d.accounts.customers.toLocaleString('vi-VN')} hồ sơ khách`} />}
        {isAdmin && d.accounts && <Kpi label="Truy cập bị từ chối (7 ngày)" value={d.accounts.failed_audit_7d} hint="theo nhật ký kiểm toán" />}
      </div>

      <div className="tabs" role="tablist">
        {TABS.map(([k, label]) => <button key={k} role="tab" aria-selected={tab === k} className={`tab${tab === k ? ' active' : ''}`} onClick={() => setTab(k)}>{label}</button>)}
      </div>

      {tab === 'overview' && (
        <div className="card">
          <h4 className="card-title">Lượt dự báo theo ngày</h4>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={trend}><CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" /><XAxis dataKey="date" /><YAxis allowDecimals={false} /><Tooltip />
              <Line type="monotone" dataKey="count" name="Lượt" stroke="#2347c5" strokeWidth={2} dot={false} /></LineChart>
          </ResponsiveContainer>
          <small className="muted">Ngày có ít lượt hơn ngưỡng ẩn ({d.min_cell ?? 5}) hiển thị 0 để tránh suy ra cá nhân.</small>
        </div>
      )}

      {tab === 'risk' && (
        <div className="card">
          <h4 className="card-title">Phân bố mức rủi ro</h4>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={level}><XAxis dataKey="name" /><YAxis allowDecimals={false} /><Tooltip />
              <Bar dataKey="count" name="Số hồ sơ">{level.map((x) => <Cell key={x.name} fill={RISK[x.level - 1]} />)}</Bar></BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {tab === 'segment' && (
        <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
          <table className="data">
            <thead><tr><th>Phân khúc</th><th>Số hồ sơ</th><th>Tỷ trọng</th><th>PD trung bình</th></tr></thead>
            <tbody>
              {seg.length === 0 && <tr><td colSpan={4} className="empty">Chưa có dữ liệu.</td></tr>}
              {seg.map((x) => (
                <tr key={x.name}>
                  <td><b>{x.name}</b></td>
                  <td>{x.hidden ? 'ẩn' : x.count.toLocaleString('vi-VN')}</td>
                  <td>
                    {x.hidden || !segTotal ? '–' : (
                      <div className="hist-pd" style={{ '--c': 'var(--brand-600)' }}>
                        <div className="bar"><i style={{ width: `${(x.count / segTotal) * 100}%` }} /></div>
                        <b>{((x.count / segTotal) * 100).toFixed(0)}%</b>
                      </div>
                    )}
                  </td>
                  <td>{pct(x.pd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted" style={{ fontSize: 12 }}>{d.note} Mô hình: {d.by_model.map((m) => `${m.model} (${num(m.count)})`).join(', ') || '–'}</p>
    </>
  )
}

const LV = ['', 'Rất thấp', 'Thấp', 'Trung bình', 'Cao', 'Rất cao']
function MyOverview() {
  const [rows, setRows] = useState(null)
  useEffect(() => { axiosClient.get('/my-predictions', { params: { limit: 5 } }).then((r) => setRows(Array.isArray(r) ? r : [])).catch(() => setRows([])) }, [])
  if (rows === null) return <p>Đang tải...</p>
  if (!rows.length) return (
    <div className="card" style={{ marginTop: 12 }}>
      <h3 style={{ marginTop: 0 }}>Bạn chưa có dự đoán nào</h3>
      <p>Nhập thông tin thẻ tín dụng để nhận xác suất vỡ nợ, điểm tín dụng và mức rủi ro. Kết quả sẽ được lưu vào lịch sử của bạn.</p>
      <Link to="/predict"><button className="primary">Bắt đầu dự báo</button></Link>
    </div>
  )
  const last = rows[0]
  const when = (iso) => (iso ? new Date(iso).toLocaleString('vi-VN', { dateStyle: 'short', timeStyle: 'short' }) : '–')
  return (
    <>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(190px,1fr))', gap: 12, marginTop: 12 }}>
        <Kpi label="Lần dự báo gần nhất" value={when(last.created_at)} />
        <Kpi label="Xác suất vỡ nợ (PD)" value={pct(last.probability_default)} />
        <Kpi label="Mức rủi ro" value={LV[last.risk_level] || last.risk_label || '–'} hint={`Mức ${last.risk_level}/5`} />
        <Kpi label="Điểm tín dụng" value={last.credit_score != null ? Math.round(last.credit_score) : '–'} />
      </div>
      <div className="card" style={{ marginTop: 12 }}>
        <h4 style={{ marginTop: 0 }}>Các lần dự báo gần đây của bạn</h4>
        <table className="data"><thead><tr><th>Thời gian</th><th>Mức rủi ro</th><th>PD</th><th>Điểm</th></tr></thead>
          <tbody>{rows.slice(0, 5).map((r) => <tr key={r.id}><td>{when(r.created_at)}</td><td>{LV[r.risk_level] || '–'}</td><td>{pct(r.probability_default)}</td><td>{r.credit_score != null ? Math.round(r.credit_score) : '–'}</td></tr>)}</tbody></table>
        <p style={{ marginBottom: 0 }}><Link to="/history">Xem chi tiết từng lần →</Link></p>
      </div>
    </>
  )
}

export default function Dashboard() {
  const auth = useAuth()
  const canReport = auth.hasPermission('ANALYTICS_VIEW')
  const cards = [
    { to: '/predict', title: 'Dự báo rủi ro', description: 'Nhập dữ liệu tín dụng, nhận PD và đánh giá mức rủi ro.' },
    ...(canReport ? [{ to: '/explain', title: 'Giải thích SHAP', description: 'Yếu tố ảnh hưởng và what-if (dành cho người phân tích).' }] : []),
    ...(auth.authenticated ? [{ to: '/history', title: 'Lịch sử của tôi', description: 'Chỉ xem các dự đoán thuộc về tài khoản của bạn.' }] : []),
    ...(auth.hasRole('STAFF') || auth.hasRole('ADMIN') ? [{ to: '/customers', title: 'Tra cứu khách hàng', description: 'Tra cứu có kiểm soát cho nhân viên được cấp quyền.' }] : []),
    ...(canReport ? [{ to: '/operations', title: 'Lượt dự đoán', description: 'Bảng thống kê chi tiết, nhóm nhỏ được ẩn.' }, { to: '/models', title: 'Chất lượng mô hình', description: 'AUC, PR-AUC, calibration, fairness.' }, { to: '/segmentation', title: 'Phân khúc PCA / không PCA', description: 'So sánh phân cụm hai không gian.' }] : []),
    ...(auth.hasRole('ADMIN') ? [{ to: '/users', title: 'Quản lý người dùng', description: 'Gán/thu hồi quyền, khóa/mở tài khoản.' }, { to: '/audit', title: 'Audit log', description: 'Nhật ký hoạt động và truy cập bị từ chối.' }] : []),
  ]
  return (
    <section>
      <h2 className="page-title">Tổng quan</h2>
      <p className="page-sub">Vai trò: <b>{auth.roles.join(', ') || 'Khách chưa đăng nhập'}</b></p>
      {auth.authenticated && !canReport && <MyOverview />}
      {canReport && <Report isAdmin={auth.hasRole('ADMIN')} />}
      <h3 style={{ margin: '28px 0 10px', fontSize: 16 }}>Lối tắt</h3>
      <div className="qlinks">
        {cards.map((c) => (
          <Link key={c.to} className="qlink" to={c.to}>
            <b>{c.title}</b><span>{c.description}</span>
          </Link>
        ))}
      </div>
    </section>
  )
}
