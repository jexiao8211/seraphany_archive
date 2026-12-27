import { useQueryClient } from '@tanstack/react-query'
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from 'react'
import type { ReactNode } from 'react'
import * as api from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { ProfileData, RegisterData, User } from '../types'
import { isLoggedOut } from '../utils/errors'

interface AuthContextType {
  user: User | null
  /** True until it is known whether this browser is logged in. */
  isLoading: boolean
  /** The server could not say who this is. They may well be logged in. */
  isUnknown: boolean
  login: (email: string, password: string) => Promise<void>
  register: (user: RegisterData) => Promise<void>
  /** Fails when the server can't be reached: the login is then still valid. */
  logout: () => Promise<void>
  updateProfile: (profile: ProfileData) => Promise<void>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isUnknown, setIsUnknown] = useState(false)
  const otherTabs = useRef<BroadcastChannel>(undefined)
  const userId = user?.id ?? null

  const forgetUser = useCallback(() => {
    setUser(null)
    setIsUnknown(false)
    // The next person to log in on this browser must not see any of this.
    queryClient.removeQueries({ queryKey: queryKeys.orders.all })
    queryClient.removeQueries({ queryKey: queryKeys.admin.all })
  }, [queryClient])

  useEffect(() => api.onSessionExpired(forgetUser), [forgetUser])

  useEffect(() => {
    api
      .getCurrentUser()
      .then(setUser)
      .catch((error) => setIsUnknown(!isLoggedOut(error)))
      .finally(() => setIsLoading(false))
  }, [])

  // All tabs share one login. When it becomes someone else's in another tab, this one starts again,
  // or it would show one person's name and act for the other. A layout effect, so that no message is
  // compared with the previous login after the page already shows the new one.
  useLayoutEffect(() => {
    let channel: BroadcastChannel
    try {
      channel = new BroadcastChannel('seraphany_login')
    } catch {
      return // A browser may block this along with storage. The shop works without it.
    }
    channel.onmessage = ({ data }) => {
      if (data !== userId) window.location.reload()
    }
    otherTabs.current = channel
    return () => channel.close()
  }, [userId])

  const startSession = (newUser: User) => {
    otherTabs.current?.postMessage(newUser.id)
    setUser(newUser)
  }

  const login = async (email: string, password: string) =>
    startSession(await api.login({ email, password }))

  const register = async (newUser: RegisterData) => startSession(await api.register(newUser))

  const logout = async () => {
    await api.logout()
    otherTabs.current?.postMessage(null)
    forgetUser()
  }

  const updateProfile = async (profile: ProfileData) => setUser(await api.updateProfile(profile))

  return (
    <AuthContext.Provider
      value={{ user, isLoading, isUnknown, login, register, logout, updateProfile }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within an AuthProvider')
  return context
}
