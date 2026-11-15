import { useEffect, useState } from 'react'
import axiosClient from '../services/axiosClient'

export default function AuditLog() {
  const [rows, setRows] = useState([]), [error, setError] = useState(''), [loading, setLoading] = useState(true)
  const [limit, setLimit] = useState(100), [onlyFail, setOnlyFail] = useState(false), [q, setQ] = useState('')
  useEffect(() => {
    setLoading(true)
    axiosClient.get(`/operations/audit?limit=${limit}`).then((v) => { setRows(v.rows); setError('') })
      .catch((e) => setError(e.message)).finally(() => setLoading(false))
  }, [limit])
  const shown = rows.filter((r) => (!onlyFail || !r.success) && (!q || `${r.action} ${r.resource} ${r.endpoint}`.toLowerCase().includes(q.toLowerCase())))
  const fails = rows.filter((r) => !r.success).length
  return (
    <div>
      <h2 className="page-title">Nhật ký truy vết</h2>
      <p className="page-sub">Chỉ ADMIN xem được. Không hiển thị thông tin định danh khách hàng hay nội dung request.</p>
      {error && <div className="alert error" role="alert">{error}</div>}
      <div className="card" style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
        <input placeholder="Lọc theo hành động / tài nguyên / đường dẫn" value={q} onChange={(e) => setQ(e.target.value)} style={{ flex: 1, minWidth: 220, marginTop: 0 }} />
        <select value={limit} onChange={(e) => setLimit(Number(e.target.value))} style={{ width: 120, marginTop: 0 }}>{[50, 100, 200].map((n) => <option key={n} value={n}>{n} dòng</option>)}</select>
        <label style={{ display: 'flex', gap: 6, alignItems: 'center' }}><input type="checkbox" style={{ width: 'auto', margin: 0 }} checked={onlyFail} onChange={(e) => setOnlyFail(e.target.checked)} />Chỉ bị từ chối ({fails})</label>
      </div>
      <div className="card" style={{ overflowX: 'auto', padding: 0 }}>
        <table className="data">
          <thead><tr>{['Thời gian', 'User ID', 'Hành động', 'Tài nguyên', 'Kết quả', 'Đường dẫn'].map((x) => <th key={x}>{x}</th>)}</tr></thead>
          <tbody>
            {loading && <tr><td colSpan={6} className="empty">Đang tải...</td></tr>}
            {!loading && shown.length === 0 && <tr><td colSpan={6} className="empty">Không có bản ghi.</td></tr>}
            {shown.map((r) => (
              <tr key={r.id}>
                <td>{r.created_at ? new Date(r.created_at).toLocaleString() : '–'}</td><td>{r.actor_id ?? 'Ẩn danh'}</td>
                <td>{r.action}</td><td>{r.resource}</td>
                <td><span className={`badge ${r.success ? 'ok' : 'danger'}`}>{r.success ? 'OK' : 'Từ chối'}</span></td><td>{r.endpoint}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
