import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'

const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    if (!getToken()) { setReady(true); return }
    api('/auth/me').then(setUser).catch(() => setToken(null)).finally(() => setReady(true))
    const off = () => setUser(null)
    window.addEventListener('trek:logout', off)
    return () => window.removeEventListener('trek:logout', off)
  }, [])

  const login = useCallback(async (username, password) => {
    const r = await api('/auth/login', { method: 'POST', body: { username, password } })
    setToken(r.access_token); setUser(r.user)
  }, [])
  const logout = useCallback(() => { setToken(null); setUser(null) }, [])
  const refresh = useCallback(() => api('/auth/me').then(setUser), [])
  return <Ctx.Provider value={{ user, ready, login, logout, refresh }}>{children}</Ctx.Provider>
}
