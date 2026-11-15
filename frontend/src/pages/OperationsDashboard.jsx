import { useEffect, useState } from 'react'
import axiosClient from '../services/axiosClient'

const pct = (v) => (v == null ? '–' : `${(v * 100).toFixed(1)}%`)

export default function OperationsDashboard() {
  const [d, setD] = useState(null), [error, setError] = useState('')
  useEffect(() => { axiosClient.get('/operations/overview', { params: { days: 30 } }).then(setD).catch((e) => setError(e.message)) }, [])
  const grand = d ? d.by_level.reduce((a, x) => a + (x.count || 0), 0) : 0
  const Table = ({ title, rows, keyName, label }) => (
    <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
      <h4 style={{ margin: 0, padding: '14px 16px' }}>{title}</h4>
      <table className="data">
        <thead><tr><th>{label}</th><th>Số lượt</th><th>Tỷ trọng</th><th>PD trung bình</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r[keyName]}><td>{r[keyName]}</td><td>{r.count ?? 'Ẩn (<5)'}</td><td>{r.count != null && grand ? pct(r.count / grand) : '–'}</td><td>{pct(r.mean_pd)}</td></tr>
        ))}</tbody>
      </table>
    </div>
  )
  return (
    <div>
      <h2 className="page-title">Khách hàng dự đoán trên website</h2>
      <p className="page-sub">Thống kê các lần chạy dự đoán, không phải tỷ lệ vỡ nợ đã xảy ra. Nhóm dưới 5 hồ sơ bị ẩn.</p>
      {error && <div className="alert error">{error}</div>}
      {!d && !error && <p>Đang tải...</p>}
      {d && (<>
        <div className="card"><b>Tổng lượt dự đoán: {d.total.toLocaleString()}</b> · PD trung bình: {d.mean_pd == null ? 'chưa đủ 5 hồ sơ' : pct(d.mean_pd)} · Tỷ lệ mức 4-5: {pct(d.high_risk_share)}</div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(340px,1fr))', gap: 16 }}>
          <Table title="Phân phối mức rủi ro" rows={d.by_level.map((x) => ({ ...x, name: `Mức ${x.level}` }))} keyName="name" label="Mức" />
          <Table title="Theo phân khúc" rows={d.by_segment.map((x) => ({ ...x, name: x.name || `Phân khúc ${x.segment}` }))} keyName="name" label="Nhóm" />
        </div>
        <p style={{ color: 'var(--ink-500)', fontSize: 12 }}>{d.note}</p>
      </>)}
    </div>
  )
}
