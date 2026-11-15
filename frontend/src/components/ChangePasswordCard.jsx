import { useState } from 'react'
import axiosClient from '../services/axiosClient.js'

export default function ChangePasswordCard() {
  const [cur, setCur] = useState('')
  const [pw, setPw] = useState('')
  const [pw2, setPw2] = useState('')
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (ev) => {
    ev.preventDefault()
    setMsg(''); setErr('')
    if (pw !== pw2) { setErr('Hai mật khẩu mới chưa khớp'); return }
    setBusy(true)
    try {
      const r = await axiosClient.post('/auth/change-password', { current_password: cur, new_password: pw })
      setMsg(r.message); setCur(''); setPw(''); setPw2('')
    } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }

  return (
    <div className="card" style={{ marginTop: 16 }}>
      <h3>Đổi mật khẩu</h3>
      <form onSubmit={submit} className="auth-form">
        <label>Mật khẩu hiện tại<input type="password" value={cur} onChange={e => setCur(e.target.value)} required autoComplete="current-password" /></label>
        <label>Mật khẩu mới<span className="hint"> · tối thiểu 8 ký tự</span><input type="password" value={pw} onChange={e => setPw(e.target.value)} minLength={8} required autoComplete="new-password" /></label>
        <label>Nhập lại mật khẩu mới<input type="password" value={pw2} onChange={e => setPw2(e.target.value)} minLength={8} required autoComplete="new-password" /></label>
        <button className="primary" type="submit" disabled={busy}>{busy ? 'Đang lưu...' : 'Đổi mật khẩu'}</button>
      </form>
      {err && <div className="alert error" role="alert">{err}</div>}
      {msg && <div className="alert success" role="status">{msg}</div>}
    </div>
  )
}
