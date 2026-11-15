import { useEffect, useState } from 'react'
import axiosClient from '../services/axiosClient.js'
const ALL_ROLES = ['USER','STAFF','ANALYST','ADMIN']
const PERM_DESC = {
 PREDICTION_CREATE:'Tạo dự đoán khi đã đăng nhập', PREDICTION_READ:'Xem dự đoán của mình',
 PREDICTION_HISTORY_READ:'Xem lịch sử dự đoán của mọi người', CUSTOMER_READ:'Tra cứu hồ sơ khách hàng',
 CUSTOMER_UPDATE:'Sửa hồ sơ khách hàng có sẵn', CUSTOMER_PII_READ:'Đọc dữ liệu nhận dạng (SĐT, email, CCCD) không che',
 ANALYTICS_VIEW:'Phân tích chuyên sâu: phân khúc PCA, SHAP, tổng quan vận hành', MODEL_COMPARE_VIEW:'So sánh và kiểm định mô hình',
 MODEL_CALIBRATION_VIEW:'Xem hiệu chỉnh xác suất', MODEL_DISTRIBUTION_VIEW:'Xem phân phối điểm / mức rủi ro',
 FAIRNESS_VIEW:'Xem kiểm toán công bằng theo nhóm', DRIFT_VIEW:'Theo dõi trôi dữ liệu (PSI)', PREDICT_COMPARE_VIEW:'So sánh dự đoán giữa các mô hình', MODEL_ACTIVATE:'Kích hoạt mô hình đang phục vụ',
}
function PermissionMatrix() {
 const [m,setM]=useState(null),[draft,setDraft]=useState({}),[err,setErr]=useState(''),[msg,setMsg]=useState(''),[busy,setBusy]=useState(false)
 const load=()=>axiosClient.get('/admin/users/permissions-matrix').then(d=>{setM(d);setDraft(Object.fromEntries(d.permissions.map(p=>[p.code,p.roles])))}).catch(e=>setErr(e.message))
 useEffect(()=>{load()},[])
 if(err&&!m) return <div className="alert error" role="alert">{err}</div>
 if(!m) return <p>Đang tải ma trận quyền...</p>
 const editable=new Set(m.editable_roles||[])
 const dirty=m.permissions.some(p=>JSON.stringify([...p.roles].sort())!==JSON.stringify([...(draft[p.code]||[])].sort()))
 const toggle=(code,role)=>{setMsg('');const cur=draft[code]||[];setDraft({...draft,[code]:cur.includes(role)?cur.filter(r=>r!==role):[...cur,role]})}
 const save=async()=>{
  if(!window.confirm('Lưu thay đổi phân quyền? Người dùng bị ảnh hưởng cần đăng nhập lại để có hiệu lực.'))return
  setBusy(true);setErr('');setMsg('')
  try{const r=await axiosClient.put('/admin/users/permissions-matrix',{grants:draft});setMsg(`Đã lưu ${r.changed} thay đổi. Người dùng bị ảnh hưởng cần đăng nhập lại.`);await load()}
  catch(e){setErr(e.message)}finally{setBusy(false)}
 }
 return <div className="card" style={{marginTop:16,padding:0,overflowX:'auto'}}>
  <h3 style={{margin:'12px 16px 0'}}>Bảng phân công quyền theo vai trò</h3>
  <p style={{margin:'4px 16px 8px',fontSize:13,color:'#64748b'}}>Tích hoặc bỏ tích để cấp/thu hồi quyền cho USER, STAFF, ANALYST rồi bấm Lưu. Cột ADMIN bị khoá để không ai tự tước quyền quản trị. Lưu vào PostgreSQL và ghi audit; có hiệu lực khi người dùng đăng nhập lại.</p>
  {err&&<div className="alert error" role="alert" style={{margin:'0 16px 8px'}}>{err}</div>}{msg&&<div className="alert success" role="status" style={{margin:'0 16px 8px'}}>{msg}</div>}
  <table className="data"><thead><tr><th>Quyền</th><th>Ý nghĩa</th>{m.roles.map(r=><th key={r} style={{textAlign:'center'}}>{r}</th>)}</tr></thead>
   <tbody>{m.permissions.map(p=><tr key={p.code}><td><code>{p.code}</code></td><td>{PERM_DESC[p.code]||'–'}</td>
    {m.roles.map(r=>{const on=(draft[p.code]||[]).includes(r);const was=p.roles.includes(r);return <td key={r} style={{textAlign:'center',background:on!==was?'#fef3c7':undefined}}>
     {editable.has(r)?<input type="checkbox" checked={on} onChange={()=>toggle(p.code,r)} aria-label={`${r} – ${p.code}`}/>:<span style={{color:on?'#16a34a':'#cbd5e1',fontWeight:700}}>{on?'✓':'–'}</span>}</td>})}</tr>)}</tbody></table>
  <div style={{display:'flex',gap:8,padding:16}}>
   <button type="button" className="primary" disabled={!dirty||busy} onClick={save}>{busy?'Đang lưu...':'Lưu thay đổi'}</button>
   <button type="button" className="btn" disabled={!dirty||busy} onClick={()=>setDraft(Object.fromEntries(m.permissions.map(p=>[p.code,p.roles])))}>Hoàn tác</button>
   {dirty&&<span style={{alignSelf:'center',fontSize:13,color:'#b45309'}}>Có thay đổi chưa lưu (ô tô vàng)</span>}
  </div>
 </div>
}
function ResetRequests({onTemp}) {
 const [rows,setRows]=useState(null),[err,setErr]=useState('')
 const load=()=>axiosClient.get('/admin/users/reset-requests').then(d=>setRows(d.requests)).catch(e=>setErr(e.message))
 useEffect(()=>{load()},[])
 if(err) return <div className="alert error" role="alert">{err}</div>
 if(!rows||rows.length===0) return null
 const reset=async(r)=>{
  if(!window.confirm(`Bạn đã xác minh danh tính ${r.username} (gọi lại ${r.contact_phone||'SĐT đã đăng ký'}) chưa? Đặt lại sẽ làm mật khẩu cũ mất hiệu lực.`))return
  try{onTemp(await axiosClient.post(`/admin/users/${r.user_id}/reset-password`));await load()}catch(e){setErr(e.message)}
 }
 const dismiss=async(r)=>{try{await axiosClient.post(`/admin/users/reset-requests/${r.id}/dismiss`);await load()}catch(e){setErr(e.message)}}
 return <div className="card" style={{marginBottom:16,borderLeft:'4px solid #d97706'}}>
  <h3>Yêu cầu đặt lại mật khẩu đang chờ ({rows.length})</h3>
  <p style={{fontSize:13,color:'#64748b'}}>Gọi lại đúng số điện thoại đã đăng ký để xác minh trước khi đặt lại; không đặt lại cho người chưa xác minh được.</p>
  <table className="data"><thead><tr><th>Tài khoản</th><th>SĐT liên hệ</th><th>Có email</th><th>Thời gian</th><th></th></tr></thead><tbody>
   {rows.map(r=><tr key={r.id}><td><strong>{r.username}</strong></td><td>{r.contact_phone||'—'}</td><td>{r.has_email?'Có':'Không'}</td><td>{r.created_at?new Date(r.created_at).toLocaleString('vi-VN'):'—'}</td>
    <td style={{display:'flex',gap:6}}><button type="button" className="btn" onClick={()=>reset(r)}>Đặt lại</button><button type="button" className="btn" onClick={()=>dismiss(r)}>Bỏ qua</button></td></tr>)}
  </tbody></table>
 </div>
}
export default function UserManagement() {
 const [temp,setTemp]=useState(null),[users,setUsers]=useState([]),[selected,setSelected]=useState({}),[loading,setLoading]=useState(true),[error,setError]=useState(''),[message,setMessage]=useState('')
 const load=async()=>{setLoading(true);try {const data=await axiosClient.get('/admin/users');setUsers(data.users);setError('')}catch(e){setError(e.message)}finally{setLoading(false)}}
 useEffect(()=>{load()},[])
 const act=async(action)=>{setError('');setMessage('');try{await action();setMessage('Thay đổi đã lưu vào PostgreSQL.');await load()}catch(e){setError(e.message)}}
 return <section><h2 className="page-title">Quản lý người dùng</h2><p className="page-sub">Chỉ ADMIN có quyền xem danh sách, cấp/thu hồi vai trò và khóa/mở tài khoản. Mọi thay đổi được kiểm tra ở backend và ghi audit.</p>
 {error&&<div className="alert error" role="alert">{error}</div>}{message&&<div className="alert success" role="status">{message}</div>}{loading&&<p>Đang tải...</p>}{temp&&<div className="alert success" role="status">Mật khẩu tạm của <strong>{temp.username}</strong>: <code style={{fontSize:16}}>{temp.temporary_password}</code> — chỉ hiện một lần. {temp.note} <button type="button" className="btn" onClick={()=>setTemp(null)}>Đã ghi lại</button></div>}
 <ResetRequests onTemp={setTemp}/>
 <div className="card" style={{overflowX:'auto',padding:0}}><table className="data" style={{minWidth:950}}><thead><tr>{['ID','Tài khoản','Trạng thái','Vai trò hiện tại','Gán vai trò','Khóa / Mở','Mật khẩu'].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{users.map(u=><tr key={u.id}><td>{u.id}</td><td><strong>{u.username}</strong></td><td><span className={`badge ${u.status==='ACTIVE'?'ok':'danger'}`}>{u.status}</span></td><td>{u.roles.map(role=><span key={role} className="badge">{role}<button type="button" title={`Thu hồi ${role}`} onClick={()=>{if(window.confirm(`Thu hồi ${role} của ${u.username}?`))act(()=>axiosClient.delete(`/admin/users/${u.id}/roles/${role}`))}} className="btn" style={{padding:'0 6px',marginLeft:4,border:'none',background:'transparent'}}>×</button></span>)}</td><td><div style={{display:'flex',gap:6}}><select aria-label={`Cấp vai trò cho ${u.username}`} value={selected[u.id]||'STAFF'} onChange={e=>setSelected({...selected,[u.id]:e.target.value})}>{ALL_ROLES.map(r=><option key={r}>{r}</option>)}</select><button type="button" className="btn" onClick={()=>act(()=>axiosClient.post(`/admin/users/${u.id}/roles`,{role:selected[u.id]||'STAFF'}))}>Cấp</button></div></td><td><button type="button" className="btn danger" onClick={()=>{const next=u.status==='ACTIVE'?'DISABLED':'ACTIVE';if(window.confirm(`${next==='DISABLED'?'Khóa':'Mở'} tài khoản ${u.username}?`))act(()=>axiosClient.put(`/admin/users/${u.id}/status`,{status:next}))}}>{u.status==='ACTIVE'?'Khóa':'Mở'}</button></td><td><button type="button" className="btn" onClick={async()=>{if(!window.confirm(`Đặt lại mật khẩu cho ${u.username}? Mật khẩu cũ sẽ mất hiệu lực.`))return;setError('');setMessage('');try{const r=await axiosClient.post(`/admin/users/${u.id}/reset-password`);setTemp(r)}catch(e){setError(e.message)}}}>Đặt lại</button></td></tr>)}</tbody></table></div>
 <PermissionMatrix />
 </section>
}
