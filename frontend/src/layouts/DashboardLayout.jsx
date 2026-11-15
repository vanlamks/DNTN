import { useEffect, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import LanguageSwitcher from '../components/LanguageSwitcher.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { clearSession } from '../auth/session.js'
import { useLanguage } from '../context/LanguageContext.jsx'

// Biểu tượng nét mảnh (24x24), vẽ bằng SVG để đồng nhất nét và màu với chữ.
const ICONS = {
  home: <><rect x="3" y="3" width="7" height="9" rx="1.5" /><rect x="14" y="3" width="7" height="5" rx="1.5" /><rect x="14" y="12" width="7" height="9" rx="1.5" /><rect x="3" y="16" width="7" height="5" rx="1.5" /></>,
  target: <><circle cx="12" cy="12" r="9" /><circle cx="12" cy="12" r="5" /><circle cx="12" cy="12" r="1" /></>,
  sliders: <><path d="M4 7h10M18 7h2M4 17h2M10 17h10" /><circle cx="16" cy="7" r="2" /><circle cx="8" cy="17" r="2" /></>,
  search: <><circle cx="11" cy="11" r="7" /><path d="M20 20l-3.5-3.5" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  pie: <><path d="M12 3v9h9" /><path d="M20.5 15A9 9 0 1 1 9 3.5" /></>,
  bars: <><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></>,
  flask: <><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4A2 2 0 0 0 19 18l-5-9V3" /></>,
  folder: <><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /></>,
  users: <><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.6a3.5 3.5 0 0 1 0 6.8M18.5 14.3a6.5 6.5 0 0 1 3 5.7" /></>,
  shield: <><path d="M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6z" /></>,
  user: <><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></>,
}
function Icon({ name }) {
  return <svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>
}

const links = [
  { section: 'general', to: '/', icon: 'home', label: 'dashboard' },
  { to: '/predict', icon: 'target', label: 'predict' },
  { to: '/scenario', icon: 'sliders', label: 'scenario' },
  { to: '/explain', icon: 'search', label: 'explain', permission: 'ANALYTICS_VIEW' },
  { to: '/history', icon: 'clock', label: 'history', authenticated: true },
  { section: 'analysis', to: '/segmentation', icon: 'pie', label: 'segmentation', permission: 'ANALYTICS_VIEW' },
  { to: '/operations', icon: 'bars', label: 'operations', permission: 'ANALYTICS_VIEW' },
  { to: '/models', icon: 'flask', label: 'models', permission: 'MODEL_COMPARE_VIEW' },
  { section: 'work', to: '/customers', icon: 'folder', label: 'customers', permission: 'CUSTOMER_READ', staff: true },
  { section: 'admin', to: '/users', icon: 'users', label: 'users', role: 'ADMIN' },
  { to: '/audit', icon: 'shield', label: 'audit', role: 'ADMIN' },
]

import ErrorBoundary from '../auth/ErrorBoundary.jsx'

export default function DashboardLayout({ children }) {
  const auth = useAuth()
  const { t } = useLanguage()
  const { pathname } = useLocation()
  // Thanh bên tự thu lại ở trang Đăng nhập/Đăng ký (cho khung form gọn đẹp), tự mở lại khi rời trang;
  // người dùng luôn có thể bấm nút để mở ra hoặc thu vào.
  const onAuthPage = pathname === '/account' && !auth.authenticated
  const [collapsed, setCollapsed] = useState(onAuthPage)
  useEffect(() => { setCollapsed(onAuthPage) }, [onAuthPage])
  const primary = ['ADMIN', 'ANALYST', 'STAFF', 'USER'].find((r) => auth.roles.includes(r)) || t('menu.guest')
  const visible = links.filter((x) => (!x.authenticated || auth.authenticated)
    && (!x.permission || auth.hasPermission(x.permission)) && (!x.role || auth.hasRole(x.role))
    && (!x.staff || auth.hasRole('STAFF') || auth.hasRole('ADMIN')))
  return (
    <div className={`shell${collapsed ? ' collapsed' : ''}`}>
      <button type="button" className="side-open" onClick={() => setCollapsed(false)} aria-label="Mở thanh menu" aria-expanded={!collapsed} tabIndex={collapsed ? 0 : -1}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" /></svg>
      </button>
      <aside className="sidebar" aria-hidden={collapsed}>
        <div className="brand"><span className="risk-mark" aria-hidden="true"><i /><i /><i /><i /><i /></span>Credit Risk PCA
          <button type="button" className="side-toggle" onClick={() => setCollapsed(true)} aria-label="Thu gọn thanh menu" tabIndex={collapsed ? -1 : 0}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6" /></svg>
          </button>
        </div>
        {auth.authenticated
          ? <NavLink to="/account" className="who who-link" title={t('menu.account')}><b>{auth.user?.username || t('menu.guest')}</b>{t('menu.role')}: {auth.roles.length ? auth.roles.join(', ') : primary}</NavLink>
          : <div className="who"><b>{auth.user?.username || t('menu.guest')}</b>{t('menu.role')}: {auth.roles.length ? auth.roles.join(', ') : primary}</div>}
        <nav aria-label="Điều hướng theo quyền" style={{ display: 'flex', flexDirection: 'column', gap: 2, flex: 1 }}>
          {visible.map((x, i) => {
            const showSection = x.section && (i === 0 || visible.slice(0, i).every((y) => y.section !== x.section))
            return (
              <div key={x.to} style={{ display: 'contents' }}>
                {showSection && <div className="nav-section">{t(`menu.${x.section}`)}</div>}
                <NavLink to={x.to} end={x.to === '/'} className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}><Icon name={x.icon} />{t(`menu.${x.label}`)}</NavLink>
              </div>
            )
          })}
        </nav>
        {!auth.authenticated && <NavLink to="/account" className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}><Icon name="user" />{t('menu.login')}</NavLink>}
        {auth.authenticated && <button type="button" className="logout" onClick={clearSession}>{t('menu.logout')}</button>}
        <LanguageSwitcher />
        <small>{t('menu.noteApi')}</small>
      </aside>
      <main className="main"><div className="container"><ErrorBoundary resetKey={pathname}>{children}</ErrorBoundary></div></main>
    </div>
  )
}
