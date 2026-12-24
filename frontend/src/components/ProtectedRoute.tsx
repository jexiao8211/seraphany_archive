import { Link, Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import ErrorState from './ErrorState'
import Loading from './Loading'

/** Wraps routes that need a login. Sends guests to log in, then back to where they were going. */
export default function ProtectedRoute({ adminOnly = false }: { adminOnly?: boolean }) {
  const { user, isLoading } = useAuth()
  const { pathname, search } = useLocation()

  if (isLoading) return <Loading />
  if (!user) return <Navigate to="/login" replace state={{ from: pathname + search }} />
  if (adminOnly && !user.is_admin) {
    return (
      <ErrorState title="Access denied" message="You don't have permission to open this page.">
        <Link to="/" className="button primary">
          Back to the shop
        </Link>
      </ErrorState>
    )
  }
  return <Outlet />
}
