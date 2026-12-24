import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import type { ReactNode } from 'react'

const TOAST_DURATION = 4000

interface Toast {
  id: string
  message: string
  type: 'success' | 'error' | 'warning'
}

type ShowToast = (message: string) => void

interface ToastContextType {
  showSuccess: ShowToast
  showError: ShowToast
  showWarning: ShowToast
}

const ToastContext = createContext<ToastContextType | undefined>(undefined)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])

  const remove = useCallback(
    (id: string) => setToasts((current) => current.filter((toast) => toast.id !== id)),
    []
  )

  const value = useMemo(() => {
    const show = (type: Toast['type']) => (message: string) => {
      const id = Math.random().toString(36).slice(2)
      setToasts((current) => [...current, { id, message, type }])
      setTimeout(() => remove(id), TOAST_DURATION)
    }
    return { showSuccess: show('success'), showError: show('error'), showWarning: show('warning') }
  }, [remove])

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="toast-container" role="status">
        {toasts.map(({ id, message, type }) => (
          <div key={id} className={`toast-item toast-${type}`}>
            <span className="toast-message">{message}</span>
            <button
              className="toast-close"
              onClick={() => remove(id)}
              aria-label="Close notification"
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast(): ToastContextType {
  const context = useContext(ToastContext)
  if (!context) throw new Error('useToast must be used within a ToastProvider')
  return context
}
