
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { authApi } from '@/lib/api/auth-api'
import { refreshSession, SESSION_EXPIRED_EVENT } from '@/lib/api/client'
import { tokenStore } from '@/lib/api/token-store'
import { describeDevice } from '@/lib/navigation'
import type { AuthResponse, RegisterPayload, User } from '@/types/auth'

type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

interface AuthContextValue {
  status: AuthStatus
  user: User | null
  sessionExpired: boolean
  login: (email: string, password: string, remember: boolean) => Promise<User>
  register: (payload: RegisterPayload) => Promise<User>
  /** Sign in with tokens issued elsewhere (phone + OTP verify). */
  loginWithTokens: (result: AuthResponse, remember?: boolean) => User
  /** Replace the signed-in user after the API returned a fresh copy (e.g. after a profile save). */
  updateUser: (user: User) => void
  logout: () => Promise<void>
  reloadUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [user, setUser] = useState<User | null>(null)
  const [sessionExpired, setSessionExpired] = useState(false)

  const signOutLocally = useCallback(() => {
    tokenStore.clear()
    setUser(null)
    setStatus('anonymous')
  }, [])

  useEffect(() => {
    let cancelled = false

    async function bootstrap() {
      if (!tokenStore.getRefresh()) {
        setStatus('anonymous')
        return
      }
      try {
        const refreshed = await refreshSession()
        if (!refreshed) throw new Error('refresh failed')
        const me = await authApi.me()
        if (cancelled) return
        setUser(me)
        setStatus('authenticated')
      } catch {
        if (cancelled) return
        // Network failures keep the refresh token so the next visit can retry.
        setUser(null)
        setStatus('anonymous')
      }
    }

    bootstrap()

    const onExpired = () => {
      setSessionExpired(true)
      signOutLocally()
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired)
    return () => {
      cancelled = true
      window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired)
    }
  }, [signOutLocally])

  const login = useCallback(async (email: string, password: string, remember: boolean) => {
    const result = await authApi.login({
      email: email.trim(),
      password,
      platform: 'web',
      device_name: describeDevice(),
    })
    tokenStore.save(result, remember)
    setUser(result.user)
    setSessionExpired(false)
    setStatus('authenticated')
    return result.user
  }, [])

  const register = useCallback(async (payload: RegisterPayload) => {
    const result = await authApi.register(payload)
    tokenStore.save(result, false)
    setUser(result.user)
    setSessionExpired(false)
    setStatus('authenticated')
    return result.user
  }, [])

  const loginWithTokens = useCallback((result: AuthResponse, remember = false) => {
    tokenStore.save({ access: result.access, refresh: result.refresh }, remember)
    setUser(result.user)
    setSessionExpired(false)
    setStatus('authenticated')
    return result.user
  }, [])

  const updateUser = useCallback((next: User) => {
    setUser(next)
  }, [])

  const logout = useCallback(async () => {
    const refresh = tokenStore.getRefresh()
    try {
      if (refresh) await authApi.logout(refresh)
    } catch {
      // Clear locally even if the network fails; the user asked to sign out.
    } finally {
      setSessionExpired(false)
      signOutLocally()
    }
  }, [signOutLocally])

  const reloadUser = useCallback(async () => {
    const me = await authApi.me()
    setUser(me)
  }, [])

  const value = useMemo(
    () => ({ status, user, sessionExpired, login, register, loginWithTokens, updateUser, logout, reloadUser }),
    [status, user, sessionExpired, login, register, loginWithTokens, updateUser, logout, reloadUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside <AuthProvider>')
  return context
}
