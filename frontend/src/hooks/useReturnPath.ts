import { useLocation } from 'react-router-dom'

/** Where to go after logging in: the page ProtectedRoute sent the visitor from, or the shop. */
export function useReturnPath(): string {
  const state = useLocation().state as { from?: string } | null
  return state?.from ?? '/products'
}
