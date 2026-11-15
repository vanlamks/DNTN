import { useEffect, useState } from 'react'
import { ResponsiveContainer, BarChart, Bar, CartesianGrid, Tooltip, XAxis, YAxis, Legend, LineChart, Line } from 'recharts'
import axiosClient from '../services/axiosClient'
import { useAuth } from '../auth/AuthContext.jsx'

const ALGORITHMS = ['logistic_regression', 'random_forest', 'xgboost', 'lightgbm']
const explain = e => e.status === 401 ? 'Phiên đăng nhập đã hết hạn, hãy đăng nhập lại.'
  : e.status === 403 ? 'Tài khoản này chưa được cấp quyền xem mục này (cần vai trò nhân viên, ANALYST hoặc ADMIN).'
  : e.status === 503 ? 'Máy chủ chưa có file kết quả huấn luyện (outputs/v4/metrics.json).'
  : e.status === 404 ? 'Không có kết quả cho thuật toán/seed đã chọn (seed có sẵn: 7, 42, 99, 123, 2024).'
  : `${e.message}${e.status ? ` (HTTP ${e.status})` : ' — kiểm tra backend đang chạy ở cổng 8000'}`
const fmt = n => typeof n === 'number' ? n.toFixed(4) : '—'

const LV = { ok: ['Ổn định', '#16a34a'], warn: ['Cần chú ý', '#d97706'], alert: ['Trôi đáng kể', '#dc2626'] }
function DriftPanel({ data, style }) {
  const items = data.items || []
  const top = items[0]
  const chart = top ? top.bins.map((b, i) => ({ bin: `Khoảng ${i + 1}`, 'Huấn luyện': +(b.expected * 100).toFixed(1), 'Hiện tại': +(b.actual * 100).toFixed(1) })) : []
  return <div style={style}>
    <h3>Trôi dữ liệu đầu vào (PSI)</h3>
    <p>{data.source === 'demo_synthetic' ? <strong>Lô MÔ PHỎNG có chủ đích lệch, không phải khách thật. </strong> : null}
      So sánh {data.n} hồ sơ {data.source === 'database' ? `trong ${data.days} ngày gần nhất` : 'mô phỏng'} với dữ liệu huấn luyện ({data.reference?.n} hồ sơ). Ngưỡng: &lt; {data.thresholds.warn} ổn định, {data.thresholds.warn}–{data.thresholds.alert} cần chú ý, &gt; {data.thresholds.alert} trôi đáng kể.</p>
    {data.small_sample && <div className="alert error">Mới có {data.n} hồ sơ (&lt; {data.thresholds.min_n}): PSI còn nhiễu, chưa nên kết luận.</div>}
    {items.length === 0 ? <p>Chưa có dữ liệu trong khoảng này.</p> : <>
      <div style={{overflowX:'auto'}}><table className="data"><thead><tr><th>Biến</th><th>PSI</th><th>Mức</th><th>N</th></tr></thead><tbody>
        {items.map(i => <tr key={i.feature}><td>{i.feature}</td><td>{i.psi.toFixed(4)}</td><td style={{color:LV[i.level][1],fontWeight:600}}>{LV[i.level][0]}</td><td>{i.n}</td></tr>)}
      </tbody></table></div>
      <h4 style={{marginTop:16}}>Phân phối của biến trôi mạnh nhất: {top.feature}</h4>
      <div style={{height:260}}><ResponsiveContainer><BarChart data={chart}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="bin"/><YAxis unit="%"/><Tooltip/><Legend/><Bar dataKey="Huấn luyện" fill="#94a3b8"/><Bar dataKey="Hiện tại" fill="#2563eb"/></BarChart></ResponsiveContainer></div>
    </>}
    <p style={{fontSize:13,color:'#64748b'}}>{data.disclaimer}</p>
  </div>
}

export default function ModelMonitoring() {
  const auth = useAuth()
  const [tab, setTab] = useState('compare')
  const [algorithm, setAlgorithm] = useState('lightgbm')
  const [seed, setSeed] = useState(42)
  const [data, setData] = useState(null)
  const [days, setDays] = useState(30)
  const [demo, setDemo] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    setError(''); setData(null)
    let url = '/admin/models/compare'
    if (tab === 'drift') url = `/admin/models/drift?days=${days}&demo=${demo}`
    else if (tab !== 'compare') url = `/admin/models/${algorithm}/${tab}?seed=${seed}`
    axiosClient.get(url).then(d => setData({ ...d, __tab: tab })).catch(e => setError(explain(e)))
  }, [tab, algorithm, seed, days, demo])
  const tabs = [['compare','So sánh'], ['calibration','Hiệu chỉnh PD'], ['distribution','Phân bổ rủi ro'], ['fairness','Công bằng'], ['drift','Trôi dữ liệu']]
  const style = {border:'1px solid var(--line)', borderRadius:12, padding:16, background:'white', boxShadow:'var(--shadow)'}
  const ready = data && data.__tab === tab   // tránh vẽ dữ liệu của tab cũ (gây trắng trang)
  const rows = ready ? (data.rows || []) : []
  return <div>
    <h2 className="page-title">Kiểm định mô hình và độ tin cậy</h2>
    <p className="page-sub">Số liệu lấy từ tập test tách biệt; khoảng tin cậy 95% là bootstrap của AUC, không phải độ chắc chắn của một dự đoán cá nhân.</p>
    <div className="tabs">
      {tabs.filter(([key]) => (key !== 'fairness' || auth.hasPermission('FAIRNESS_VIEW')) && (key !== 'drift' || auth.hasPermission('DRIFT_VIEW'))).map(([key,label]) => <button key={key} onClick={() => setTab(key)} className={`tab${tab===key?' active':''}`}>{label}</button>)}
    </div>
    {tab==='drift' && <div style={{display:'flex',gap:12,marginBottom:15,flexWrap:'wrap',alignItems:'center'}}>
      <label>Khoảng thời gian <select value={days} onChange={e=>setDays(Number(e.target.value))}>{[7,30,90,365].map(d=><option key={d} value={d}>{d} ngày gần nhất</option>)}</select></label>
      <label><input type="checkbox" checked={demo} onChange={e=>setDemo(e.target.checked)}/> Dùng lô mô phỏng lệch (minh hoạ)</label>
    </div>}
    {tab!=='compare' && tab!=='drift' && <div style={{display:'flex',gap:12,marginBottom:15}}>
      <label>Thuật toán <select value={algorithm} onChange={e=>setAlgorithm(e.target.value)}>{ALGORITHMS.map(a=><option key={a} value={a}>{a}</option>)}</select></label>
      <label>Seed <input type="number" value={seed} onChange={e=>setSeed(Number(e.target.value))} style={{width:90}}/></label>
    </div>}
    {error && <div className="alert error">Không thể đọc dữ liệu: {error}</div>}
    {tab==='compare' && ready && <div style={style}>
      <h3>AUC, PR-AUC, Brier và ECE</h3>
      <div style={{width:'100%',height:290}}><ResponsiveContainer><BarChart data={rows.filter(r=>r.seed===42)}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="algorithm" tick={{fontSize:10}}/><YAxis domain={[0,1]}/><Tooltip/><Legend/><Bar name="AUC" dataKey="auc" fill="#2563eb"/><Bar name="PR-AUC" dataKey="pr_auc" fill="#10b981"/></BarChart></ResponsiveContainer></div>
      <div style={{overflowX:'auto'}}><table className="data"><thead><tr>{['Algorithm','Seed','AUC','95% CI','PR-AUC','Brier','ECE','PD TB','Default thực'].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{rows.map(r=><tr key={`${r.algorithm}_${r.seed}`}>{[r.algorithm,r.seed,fmt(r.auc),(r.ci_auc_95 || []).map(fmt).join(' – ') || '—',fmt(r.pr_auc),fmt(r.brier),fmt(r.ece),fmt(r.mean_pd),fmt(r.observed_rate)].map((x,i)=><td key={i}>{x}</td>)}</tr>)}</tbody></table></div>
    </div>}
    {tab==='calibration' && ready && <div style={style}>
      <h3>Hiệu chỉnh xác suất (reliability)</h3><p>Brier trước: {fmt(data.brier_raw)} | Brier sau: {fmt(data.brier)} | ECE: {fmt(data.ece)}</p>
      <div style={{width:'100%',height:310}}><ResponsiveContainer><LineChart data={(data.bins || []).filter(x=>x.n>0)}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="mean_pd" type="number" domain={[0,1]}/><YAxis domain={[0,1]}/><Tooltip/><Legend/><Line name="Tỷ lệ vỡ nợ thực" type="monotone" dataKey="observed_rate" stroke="#2563eb"/><Line name="PD trung bình" type="monotone" dataKey="mean_pd" stroke="#10b981"/></LineChart></ResponsiveContainer></div>
    </div>}
    {tab==='distribution' && ready && <div style={style}><h3>Phân bổ 5 mức rủi ro</h3><div style={{height:320}}><ResponsiveContainer><BarChart data={data.levels || []}><CartesianGrid strokeDasharray="3 3"/><XAxis dataKey="level"/><YAxis/><Tooltip/><Legend/><Bar dataKey="n" name="Số hồ sơ" fill="#2563eb"/></BarChart></ResponsiveContainer></div><p>Tỷ lệ thực tế theo mức: {(data.levels || []).map(x=>`M${x.level}: ${x.observed_rate===null?'—':(100*x.observed_rate).toFixed(1)+'%'}`).join(' | ')}</p></div>}
    {tab==='drift' && ready && <DriftPanel data={data} style={style}/>}
    {tab==='fairness' && ready && <div style={style}><h3>Kiểm toán công bằng</h3><p>{data.disclaimer}</p><div style={{overflowX:'auto'}}><table className="data"><thead><tr>{['Nhóm','Giá trị','N','AUC','PD trung bình','Tỷ lệ thực','% mức 4–5'].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{(data.groups || []).map((x,i)=><tr key={i}>{[x.group,x.value,x.n,fmt(x.auc),fmt(x.mean_pd),fmt(x.observed_rate),fmt(x.pct_level_4_5)].map((v,j)=><td key={j}>{v}</td>)}</tr>)}</tbody></table></div></div>}
  </div>
}
