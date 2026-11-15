import { useEffect, useState } from 'react'
import { getMyProfile, updateMyProfile } from '../services/customerApi'

const EDITABLE = ['full_name', 'address']   // họ tên, địa chỉ sửa được; SĐT/Email là định danh nên chỉ bổ sung khi còn trống
const FIELDS = [['full_name', 'Họ và tên'], ['phone', 'Số điện thoại'], ['email', 'Email / Gmail'], ['address', 'Địa chỉ']]

/** Hồ sơ của chính tài khoản đang đăng nhập: chỉ bổ sung ô còn trống (không ghi đè, không tạo khách hàng khác). */
export default function MyProfileCard() {
  const [customer, setCustomer] = useState(null)
  const [draft, setDraft] = useState({})
  const [msg, setMsg] = useState(null)
  const [loaded, setLoaded] = useState(false)
  useEffect(() => {
    getMyProfile().then((r) => setCustomer(r.customer)).catch(() => {}).finally(() => setLoaded(true))
  }, [])
  if (!loaded) return null
  const save = async (e) => {
    e.preventDefault()
    const body = Object.fromEntries(Object.entries(draft).filter(([k, v]) => v && v.trim() && v.trim() !== (customer?.[k] || '')))
    if (!Object.keys(body).length) return
    try {
      const r = await updateMyProfile(body)
      setCustomer(r.customer); setDraft({})
      const skipped = r.skipped.map((s) => `${s.field}: ${s.reason}`).join('; ')
      setMsg({ ok: true, text: `Đã cập nhật: ${r.filled.join(', ') || 'không có thay đổi'}.${skipped ? ` Bỏ qua: ${skipped}.` : ''}` })
    } catch (err) { setMsg({ ok: false, text: err.message }) }
  }
  return (
    <form className="card" onSubmit={save} style={{ marginBottom: 16 }}>
      <h3 style={{ marginTop: 0 }}>Hồ sơ của tôi</h3>
      <p style={{ fontSize: 13, color: 'var(--ink-500)' }}>
        Họ tên và địa chỉ có thể sửa bất cứ lúc nào. SĐT/Gmail đã có thì khoá để bảo vệ tài khoản (thêm Gmail khi đã có SĐT vẫn là cùng một hồ sơ). Có thể đăng nhập bằng SĐT hoặc Gmail trong hồ sơ.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(220px,1fr))', gap: 10 }}>
        {FIELDS.map(([k, label]) => (
          <label key={k}>{label}
            {customer?.[k] && EDITABLE.includes(k)
              ? <input value={draft[k] ?? customer[k]} onChange={(e) => setDraft((d) => ({ ...d, [k]: e.target.value }))} />
              : customer?.[k]
              ? <input value={customer[k]} disabled />
              : <input value={draft[k] || ''} onChange={(e) => setDraft((d) => ({ ...d, [k]: e.target.value }))} placeholder="(chưa có)" />}
          </label>
        ))}
      </div>
      <button className="primary" type="submit" style={{ marginTop: 10 }}>Lưu</button>
      {msg && <p style={{ color: msg.ok ? '#166534' : '#b91c1c', fontSize: 13 }}>{msg.text}</p>}
    </form>
  )
}
