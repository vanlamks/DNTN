import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import axiosClient from '../services/axiosClient.js'
import MyProfileCard from '../components/MyProfileCard.jsx'
import ChangePasswordCard from '../components/ChangePasswordCard.jsx'
import PredictionResult from '../components/PredictionResult.jsx'
import AffordabilityPanel from '../components/AffordabilityPanel.jsx'
import PredictionNotes from '../components/PredictionNotes.jsx'
import Modal from '../components/Modal.jsx'

const LEVEL_CLASS = ['', 'ok', 'ok', 'warn', 'danger', 'danger']
const fmtTime = (iso) => (iso ? new Date(iso).toLocaleString('vi-VN', { dateStyle: 'short', timeStyle: 'medium' }) : '–')

export default function History() {
  const [items, setItems] = useState([]), [error, setError] = useState(''), [loading, setLoading] = useState(true)
  const [openId, setOpenId] = useState(null)
  const close = useCallback(() => setOpenId(null), [])
  const [detail, setDetail] = useState({})            // id -> { loading, data, error }
  const authed = !!sessionStorage.getItem('credit_access_token')
  const canAnalyze = (() => { try { return JSON.parse(sessionStorage.getItem('credit_permissions') || '[]').includes('ANALYTICS_VIEW') } catch { return false } })()
  useEffect(() => {
    if (!authed) return
    axiosClient.get('/my-predictions').then((r) => setItems(Array.isArray(r) ? r : r.predictions || []))
      .catch((e) => setError(e.message)).finally(() => setLoading(false))
  }, [authed])

  const toggle = async (id) => {
    setOpenId(id)
    if (detail[id]?.data) return
    setDetail((p) => ({ ...p, [id]: { loading: true } }))
    try {
      const data = await axiosClient.get(`/my-predictions/${id}`)
      setDetail((p) => ({ ...p, [id]: { data } }))
    } catch (e) {
      setDetail((p) => ({ ...p, [id]: { error: e.message || 'Không tải được chi tiết' } }))
    }
  }

  if (!authed) return <p>Bạn cần <Link to="/account">đăng nhập</Link> để xem lịch sử.</p>
  const d = openId != null ? detail[openId] : null
  const cols = canAnalyze ? 7 : 6
  return (
    <section>
      <h2 className="page-title">Lịch sử dự đoán</h2>
      <p className="page-sub">Chỉ gồm các dự đoán thuộc về tài khoản của bạn. Bấm một dòng để xem nguyên nhân và phân tích của lần đó.</p>
      <MyProfileCard />
      <ChangePasswordCard />
      {error && <div className="alert error" role="alert">{error}</div>}
      <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
        <table className="data">
          <thead><tr><th>Thời gian</th><th>Mức rủi ro</th><th>Xác suất vỡ nợ</th><th>Điểm tín dụng</th>{canAnalyze && <th>Phân khúc</th>}<th></th></tr></thead>
          <tbody>
            {loading && <tr><td colSpan={cols} className="empty">Đang tải...</td></tr>}
            {!loading && !error && items.length === 0 && <tr><td colSpan={cols} className="empty">Chưa có dự đoán nào. Vào “Dự báo rủi ro” để tạo dự đoán đầu tiên.</td></tr>}
            {items.map((it, i) => {
              const id = it.id
              const pdv = typeof it.probability_default === 'number' ? it.probability_default : null
              return (
                <tr key={id || i} className="hist-row" onClick={() => toggle(id)}>
                  <td>{fmtTime(it.created_at)}</td>
                  <td><span className={`badge ${LEVEL_CLASS[it.risk_level] || ''}`}>{it.risk_label || it.risk_level || '–'}</span></td>
                  <td>
                    {pdv != null ? (
                      <div className="hist-pd" style={{ '--c': `var(--risk-${it.risk_level || 1})` }}>
                        <div className="bar"><i style={{ width: `${Math.min(100, pdv * 100)}%` }} /></div>
                        <b>{(pdv * 100).toFixed(1)}%</b>
                      </div>
                    ) : '–'}
                  </td>
                  <td>{it.credit_score != null ? Math.round(it.credit_score) : '–'}</td>
                  {canAnalyze && <td>{it.segment != null && it.segment >= 0 ? `Nhóm ${it.segment}` : <span style={{ color: 'var(--ink-300)' }}>Chưa xếp nhóm</span>}</td>}
                  <td style={{ textAlign: 'right' }}><button type="button" className="btn" onClick={(e) => { e.stopPropagation(); toggle(id) }}>Xem chi tiết</button></td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {openId != null && (
        <Modal title="Chi tiết lần dự đoán" subtitle={d?.data ? `${fmtTime(d.data.created_at)}${d.data.input_summary?.AGE != null ? ` · tuổi ${d.data.input_summary.AGE}` : ''}${d.data.input_summary?.LIMIT_BAL != null ? ` · hạn mức ${Number(d.data.input_summary.LIMIT_BAL).toLocaleString('vi-VN')} NT$` : ''}` : undefined} onClose={close}>
          {(!d || d.loading) && <p className="empty">Đang tải chi tiết...</p>}
          {d?.error && <div className="alert error" role="alert">{d.error}</div>}
          {d?.data && (
            <div>
              <PredictionResult result={d.data} />
              {d.data.affordability
                ? <AffordabilityPanel data={d.data.affordability} ensemble={d.data.ensemble} detailed={canAnalyze} />
                : <p style={{ fontSize: 13, color: 'var(--ink-500)' }}>Lần dự đoán này không khai thông tin bổ sung (thu nhập, nhà ở, nợ…), nên chỉ có kết quả từ lịch sử thẻ tín dụng.</p>}
              <PredictionNotes result={d.data} detailed={canAnalyze} />
            </div>
          )}
        </Modal>
      )}
    </section>
  )
}
