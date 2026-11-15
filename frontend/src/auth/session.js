const TOKEN = 'credit_access_token'
const USER = 'credit_user'
const ROLES = 'credit_roles'
const PERMISSIONS = 'credit_permissions'
export const AUTH_CHANGED = 'credit-auth-changed'
function arrayFrom(key) {
  try { const v = JSON.parse(sessionStorage.getItem(key) || '[]'); return Array.isArray(v) ? v : [] }
  catch { return [] }
}
export function readSession() {
  let user = null
  try { user = JSON.parse(sessionStorage.getItem(USER) || 'null') } catch { /* discard corrupted cache */ }
  return { authenticated: !!sessionStorage.getItem(TOKEN), user, roles: arrayFrom(ROLES), permissions: arrayFrom(PERMISSIONS) }
}
export function saveSession(payload) {
  sessionStorage.setItem(TOKEN, payload.access_token)
  sessionStorage.setItem(USER, JSON.stringify(payload.user))
  sessionStorage.setItem(ROLES, JSON.stringify(payload.user?.roles || []))
  sessionStorage.setItem(PERMISSIONS, JSON.stringify(payload.user?.permissions || []))
  window.dispatchEvent(new Event(AUTH_CHANGED))
}
export function clearSession() {
  ;[TOKEN, USER, ROLES, PERMISSIONS].forEach(key => sessionStorage.removeItem(key))
  // Đăng xuất: xoá các ô đã nhớ của biểu mẫu (tránh lộ dữ liệu trên máy dùng chung).
  try { Object.keys(sessionStorage).filter(k => k.startsWith('credit_form_') || k === 'credit_claim_identity').forEach(k => sessionStorage.removeItem(k)) } catch { /* bỏ qua */ }
  window.dispatchEvent(new Event(AUTH_CHANGED))
}
