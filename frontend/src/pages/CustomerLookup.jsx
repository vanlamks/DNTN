import { useState } from 'react'
import { lookupCustomer } from '../services/customerApi.js'

export default function CustomerLookup() {
  const [field, setField] = useState('phone'), [value, setValue] = useState(''), [result, setResult] = useState(null)
  const [error, setError] = useState(''), [loading, setLoading] = useState(false)
  const search = async (e) => {
    e.preventDefault(); setError(''); setResult(null); setLoading(true)
    try { setResult(await lookupCustomer(field, value.trim())) } catch (err) { setError(err.message) } finally { setLoading(false) }
  }
  const fin = result?.last_financial_data || {}
  return (
    <section>
      <h2 className="page-title">Tra cứu khách hàng</h2>
      <p className="page-sub">Dành cho STAFF / ADMIN. Chỉ tìm hồ sơ phục vụ công việc được ủy quyền; API giới hạn tốc độ và ghi nhận truy cập.</p>
      <form className="card" onSubmit={search} style={{ display: 'flex', gap: 12, alignItems: 'end', flexWrap: 'wrap' }}>
        <label>Loại định danh<select value={field} onChange={(e) => setField(e.target.value)}><option value="phone">Số điện thoại</option><option value="email">Email</option></select></label>
        <label style={{ flex: 1, minWidth: 200 }}>Giá trị tìm kiếm<input required value={value} onChange={(e) => setValue(e.target.value)} /></label>
        <button className="primary" disabled={loading}>{loading ? 'Đang tìm...' : 'Tra cứu'}</button>
      </form>
      {error && <div className="alert error" role="alert">{error}</div>}
      {result && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Hồ sơ #{result.id}</h3>
          <p>Dự đoán gần nhất: <b>{result.last_prediction_at ? new Date(result.last_prediction_at).toLocaleString() : 'Chưa có'}</b></p>
          {Object.keys(fin).length > 0 && (
            <table className="data"><tbody>{Object.entries(fin).map(([k, v]) => <tr key={k}><td style={{ width: '40%', color: 'var(--ink-500)' }}>{k}</td><td>{String(v)}</td></tr>)}</tbody></table>
          )}
          <small style={{ color: 'var(--ink-500)' }}>Chỉ dùng thông tin theo đúng mục đích công việc.</small>
        </div>
      )}
    </section>
  )
}
