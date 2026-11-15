import { createContext, useContext, useEffect, useState } from 'react'
import { AUTH_CHANGED, readSession } from './session.js'
const AuthContext = createContext(null)
export function AuthProvider({children}) {
  const [session, setSession] = useState(readSession)
  useEffect(() => {
    const update = () => setSession(readSession())
    window.addEventListener(AUTH_CHANGED, update)
    window.addEventListener('storage', update)
    return () => { window.removeEventListener(AUTH_CHANGED, update); window.removeEventListener('storage', update) }
  }, [])
  const hasPermission = (p) => session.authenticated && session.permissions.includes(p)
  const hasRole = (r) => session.authenticated && session.roles.includes(r)
  return <AuthContext.Provider value={{...session, hasPermission, hasRole}}>{children}</AuthContext.Provider>
}
export const useAuth = () => useContext(AuthContext)
