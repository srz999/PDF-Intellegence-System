import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import type { User } from '../types'
import * as authApi from '../api/auth'
import { getToken, setToken } from '../api/client'
import { setLoginNotice } from '../utils/loginNotice'

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  signup: (name: string, email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = getToken()
    if (!token) {
      setLoading(false)
      return
    }
    authApi
      .me()
      .then(setUser)
      .catch(() => setToken(null))
      .finally(() => setLoading(false))
  }, [])

  async function login(email: string, password: string) {
    const res = await authApi.login(email, password)
    setToken(res.access_token)
    setUser(res.user)
  }

  async function signup(name: string, email: string, password: string) {
    const res = await authApi.signup(name, email, password)
    setToken(res.access_token)
    setUser(res.user)
  }

  function logout() {
    setToken(null)
    setUser(null)
  }

  // Fired by the API client (see api/client.ts) when a request comes back
  // 401 because the session's JWT has expired. Clearing `user` here makes
  // ProtectedRoute redirect to /login on its own; the login notice makes
  // that landing show a one-time "your session expired" message.
  useEffect(() => {
    function handleSessionExpired() {
      setUser(null)
      setLoginNotice('Your session expired. Please log in again.')
    }
    window.addEventListener('pdfintel:session-expired', handleSessionExpired)
    return () => window.removeEventListener('pdfintel:session-expired', handleSessionExpired)
  }, [])

  return (
    <AuthContext.Provider value={{ user, loading, login, signup, logout }}>{children}</AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
