import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import axiosClient from '../services/axiosClient.js'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const [pw, setPw] = useState('')
  const [pw2, setPw2] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState('')
  const [error, setError] = useState('')

  const submit = async (ev) => {
    ev.preventDefault()
    if (pw !== pw2) { setError('Hai mật khẩu chưa khớp'); return }
    setBusy(true); setError('')
    try {
      const r = await axiosClient.post('/auth/reset-password', { token, new_password: pw })
      setDone(r.message)
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  return (
    <section className="auth-wrap" style={{ maxWidth: 460, margin: '32px auto' }}>
      <h2>Đặt mật khẩu mới</h2>
      {!token ? (
        <div className="alert error" role="alert">Thiếu mã đặt lại. Hãy mở lại liên kết trong email hoặc <Link to="/forgot-password">yêu cầu liên kết mới</Link>.</div>
      ) : done ? (
        <>
          <div className="alert success" role="status">{done}</div>
          <p><Link to="/account">Đăng nhập</Link></p>
        </>
      ) : (
        <form onSubmit={submit} className="auth-form">
          <label>Mật khẩu mới<span className="hint"> · tối thiểu 8 ký tự</span>
            <input type="password" value={pw} onChange={e => setPw(e.target.value)} minLength={8} required autoComplete="new-password" />
          </label>
          <label>Nhập lại mật khẩu mới
            <input type="password" value={pw2} onChange={e => setPw2(e.target.value)} minLength={8} required autoComplete="new-password" />
          </label>
          <button className="primary" type="submit" disabled={busy}>{busy ? 'Đang lưu...' : 'Đổi mật khẩu'}</button>
        </form>
      )}
      {error && <div className="alert error" role="alert">{error} {error.includes('hết hạn') && <Link to="/forgot-password">Yêu cầu liên kết mới</Link>}</div>}
    </section>
  )
}
