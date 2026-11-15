import { Link, useLocation } from 'react-router-dom'
import { useAuth } from './AuthContext.jsx'
export default function ProtectedRoute({children, permission, role, staffOnly=false}) {
  const auth = useAuth()
  const location = useLocation()
  if (!auth.authenticated) return <section className="card" role="alert"><h2>Yêu cầu đăng nhập</h2><p>Bạn cần đăng nhập để sử dụng chức năng này.</p><Link to="/account" state={{from: location.pathname}}>Đăng nhập</Link></section>
  if ((permission && !auth.hasPermission(permission)) || (role && !auth.hasRole(role)) || (staffOnly && !auth.hasRole('STAFF') && !auth.hasRole('ADMIN'))) {
    return <section className="card" role="alert"><h2>403 – Không đủ quyền</h2><p>Tài khoản của bạn không có quyền mở trang này. Liên hệ ADMIN nếu cần cấp quyền.</p><Link to="/">Quay về tổng quan</Link></section>
  }
  return children
}
