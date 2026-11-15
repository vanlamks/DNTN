import { useState } from 'react'
import { Link } from 'react-router-dom'
import axiosClient from '../services/axiosClient.js'

export default function ForgotPassword() {
  const [identifier, setIdentifier] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState('')
  const [error, setError] = useState('')

  const submit = async (ev) => {
    ev.preventDefault()
    setBusy(true); setError('')
    try {
      const r = await axiosClient.post('/auth/forgot-password', { identifier: identifier.trim() })
      setDone(r.message)
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  return (
    <section className="auth-wrap" style={{ maxWidth: 460, margin: '32px auto' }}>
      <h2>Quên mật khẩu</h2>
      <p className="page-sub">Nhập tên tài khoản hoặc email đã đăng ký. Chúng tôi gửi liên kết đặt lại mật khẩu (hiệu lực 15 phút, dùng một lần) tới email của tài khoản.</p>
      {done ? (
        <div className="alert success" role="status">{done}</div>
      ) : (
        <form onSubmit={submit} className="auth-form">
          <label>Tên tài khoản hoặc email
            <input value={identifier} onChange={e => setIdentifier(e.target.value)} required minLength={3} autoComplete="username" />
          </label>
          <button className="primary" type="submit" disabled={busy}>{busy ? 'Đang gửi...' : 'Gửi liên kết đặt lại'}</button>
        </form>
      )}
      {error && <div className="alert error" role="alert">{error}</div>}
      <p style={{ marginTop: 16 }}><Link to="/account">Quay lại đăng nhập</Link></p>
      <p className="hint">Tài khoản chưa có email? Nhờ quản trị viên đặt lại mật khẩu cho bạn.</p>
    </section>
  )
}
