import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import axiosClient from '../services/axiosClient.js'
import { saveSession } from '../auth/session.js'
import { useLocation } from 'react-router-dom'

// Minh hoạ: bốn cụm khách hàng trên mặt phẳng PC1–PC2, tô theo thang rủi ro (điểm sinh cố định, không dữ liệu thật).
const CLUSTERS = [
  { cx: 92, cy: 168, rx: 44, ry: 26, c: 'var(--risk-1)', n: 24 },
  { cx: 168, cy: 128, rx: 30, ry: 22, c: 'var(--risk-2)', n: 14 },
  { cx: 214, cy: 176, rx: 34, ry: 24, c: 'var(--risk-3)', n: 18 },
  { cx: 290, cy: 74, rx: 24, ry: 20, c: 'var(--risk-5)', n: 12 },
]
function makePoints() {
  let seed = 7
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647 }
  const pts = []
  CLUSTERS.forEach((k, ki) => {
    for (let i = 0; i < k.n; i++) {
      const a = rnd() * Math.PI * 2, r = Math.sqrt(rnd())
      pts.push({ x: k.cx + Math.cos(a) * r * k.rx, y: k.cy + Math.sin(a) * r * k.ry, c: k.c, k: ki })
    }
  })
  return pts
}
const POINTS = makePoints()

function ClusterArt() {
  return (
    <svg className="auth-art" viewBox="0 0 360 240" role="img" aria-label="Minh hoạ bốn cụm khách hàng theo mức rủi ro trên mặt phẳng hai thành phần chính">
      <path d="M28 212V24M28 212H340" stroke="var(--ink-300)" strokeWidth="1.5" fill="none" strokeLinecap="round" />
      <text x="340" y="230" textAnchor="end" className="ax">PC1</text>
      <text x="20" y="30" textAnchor="end" className="ax" transform="rotate(-90 20 30)">PC2</text>
      {CLUSTERS.map((k, i) => <ellipse key={i} cx={k.cx} cy={k.cy} rx={k.rx + 8} ry={k.ry + 8} fill={k.c} opacity=".10" stroke={k.c} strokeOpacity=".45" strokeDasharray="4 4" />)}
      {POINTS.map((p, i) => <circle key={i} cx={p.x.toFixed(1)} cy={p.y.toFixed(1)} r="3.6" fill={p.c} opacity=".85" />)}
    </svg>
  )
}

export default function Account() {
  const [mode, setMode] = useState('login')
  // SĐT/Gmail khách đã nhập khi dự đoán được nhớ tạm để điền sẵn vào form đăng ký (sửa được).
  const saved = (() => {
    const read = (k) => { try { return JSON.parse(sessionStorage.getItem(k) || 'null') || {} } catch { return {} } }
    const a = read('credit_claim_identity'); const b = read('credit_form_identity')   // b: các ô đang nhớ ở biểu mẫu dự báo
    return { full_name: a.full_name || b.full_name || '', phone: a.phone || b.phone || '', email: a.email || b.email || '' }
  })()
  const [username, setUsername] = useState(saved.phone || '')
  const [email, setEmail] = useState(saved.email || '')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const navigate = useNavigate()
  const location = useLocation()
  const claim = sessionStorage.getItem('credit_claim_token')
  const submit = async (ev) => {
    ev.preventDefault()
    setError(''); setNotice('')
    try {
      if (mode === 'register') {
        const result = await axiosClient.post('/auth/register', {
          username, email: email.trim() || null, password, claim_token: claim || null,
        })
        sessionStorage.removeItem('credit_claim_token'); sessionStorage.removeItem('credit_claim_identity')
        setNotice(result.prediction_claimed ? 'Đã liên kết kết quả dự đoán. Hãy đăng nhập.' : 'Tạo tài khoản thành công. Hãy đăng nhập.')
        setMode('login')
      } else {
        const result = await axiosClient.post('/auth/login', { identifier: username, password })
        saveSession(result)
        navigate(location.state?.from || '/history', { replace: true })
      }
    } catch(err) { setError(err.message) }
  }
  const register = mode === 'register'
  return (
    <section className="auth">
      <aside className="auth-side">
        <h2>Credit Risk PCA</h2>
        <p>Đánh giá và dự báo rủi ro tín dụng theo phân khúc khách hàng.</p>
        <ClusterArt />
        <ul>
          <li>Xác suất vỡ nợ, điểm tín dụng và mức rủi ro cho từng hồ sơ</li>
          <li>Lưu lịch sử để xem lại kết quả và nguyên nhân</li>
          <li>Thử kịch bản: đổi đầu vào và xem dự báo thay đổi</li>
        </ul>
      </aside>
      <div className="auth-main">
        <div className="seg" role="tablist" aria-label="Chế độ">
          <button type="button" role="tab" aria-selected={!register} className={!register ? 'on' : ''} onClick={() => { setMode('login'); setError('') }}>Đăng nhập</button>
          <button type="button" role="tab" aria-selected={register} className={register ? 'on' : ''} onClick={() => { setMode('register'); setError('') }}>Đăng ký</button>
        </div>
        <h2>{register ? 'Tạo tài khoản' : 'Chào mừng quay lại'}</h2>
        {claim && <div className="alert success">Bạn có kết quả dự đoán chưa nhận. Đăng ký để đưa kết quả này vào lịch sử cá nhân.</div>}
        {(saved.phone || saved.email) && <div className="alert success">SĐT/Gmail bạn đã nhập khi dự đoán được điền sẵn ở tab Đăng ký, bạn có thể sửa.</div>}
        <form onSubmit={submit} className="auth-form">
          <label>{register ? 'Tên tài khoản' : 'Tên tài khoản, email hoặc SĐT'}<input value={username} onChange={e => setUsername(e.target.value)} minLength={3} required autoComplete="username" /></label>
          {register && <label>Email (không bắt buộc)<input type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" /></label>}
          <label>Mật khẩu{register && <span className="hint"> · tối thiểu 8 ký tự</span>}<input type="password" value={password} onChange={e => setPassword(e.target.value)} minLength={8} required autoComplete={register ? 'new-password' : 'current-password'} /></label>
          <button className="primary" type="submit">{register ? 'Tạo tài khoản' : 'Đăng nhập'}</button>
        </form>
        {!register && <p style={{ marginTop: 8 }}><Link to="/forgot-password">Quên mật khẩu?</Link></p>}
        {error && <div className="alert error" role="alert">{error}</div>}
        {notice && <div className="alert success" role="status">{notice}</div>}
      </div>
    </section>
  )
}
