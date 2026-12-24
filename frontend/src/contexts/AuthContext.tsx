import { useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import * as api from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { RegisterData, User } from '../types'
import { authStorage } from '../utils/auth'

interface AuthContextType {
  user: User | null
  isLoading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
  register: (userData: RegisterData) => Promise<void>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(() => authStorage.getToken() !== null)

  const logout = useCallback(() => {
    authStorage.clear()
    setUser(null)
    // The next person to log in on this browser must not see these orders.
    queryClient.removeQueries({ queryKey: queryKeys.orders.all })
  }, [queryClient])

  useEffect(() => api.onSessionExpired(logout), [logout])

  // Restore the session if there is a saved token.
  useEffect(() => {
    if (!authStorage.getToken()) return
    api
      .getCurrentUser()
      .then(setUser)
      // An expired token has already logged the user out, through onSessionExpired. After any other
      // problem, such as the server being down, the token is kept so that a reload can try again.
      .catch(() => {})
      .finally(() => setIsLoading(false))
  }, [])

  const login = async (email: string, password: string) => {
    authStorage.setToken(await api.login({ email, password }))
    try {
      setUser(await api.getCurrentUser())
    } catch (error) {
      logout() // or a login reported as failed would succeed on the next reload
      throw error
    }
  }

  const register = async (userData: RegisterData) => {
    await api.register(userData)
    await login(userData.email, userData.password)
  }

  return (
    <AuthContext.Provider value={{ user, isLoading, login, logout, register }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within an AuthProvider')
  return context
}
