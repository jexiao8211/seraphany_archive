import { useQuery } from '@tanstack/react-query'
import { NavLink, Outlet } from 'react-router-dom'
import { useToast } from '../contexts/ToastContext'
import { getAdminSummary, retryEmails } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import { getErrorMessage } from '../utils/errors'
import { useAdminMutation } from './admin/useAdminMutation'

const REFRESH_MS = 60_000

/** The admin pages' tabs. A number on a tab is how many things there need attention. */
export default function AdminLayout() {
  const { showSuccess, showError } = useToast()
  const { data: summary } = useQuery({
    queryKey: queryKeys.admin.summary,
    queryFn: getAdminSummary,
    refetchInterval: REFRESH_MS,
  })
  const retry = useAdminMutation<void, void>({
    mutationFn: retryEmails,
    onSuccess: () => showSuccess('The emails are being sent again'),
    onError: (error) => showError(getErrorMessage(error, 'Could not send the emails again.')),
  })
  const failedEmails = summary?.failed_emails ?? 0
  const tabs = [
    {
      to: '/admin/orders',
      label: 'Orders',
      count: (summary?.orders_to_ship ?? 0) + (summary?.refunds_to_fix ?? 0),
    },
    { to: '/admin/products', label: 'Products' },
    { to: '/admin/messages', label: 'Messages', count: summary?.new_messages },
    { to: '/admin/users', label: 'Users' },
    { to: '/admin/settings', label: 'Settings' },
  ]
  return (
    <>
      <nav className="admin-nav" aria-label="Admin">
        {tabs.map(({ to, label, count }) => (
          <NavLink key={to} to={to} className="admin-nav-link">
            {label}
            {!!count && <span className="admin-nav-count">{count}</span>}
          </NavLink>
        ))}
      </nav>
      {failedEmails > 0 && (
        <div className="admin-notice">
          <p className="admin-problem" role="status">
            {failedEmails === 1 ? '1 email' : `${failedEmails} emails`} could not be sent. Check the
            mail settings, then{' '}
            <button onClick={() => retry.mutate()} disabled={retry.isPending} className="text-link">
              Try again
            </button>
          </p>
        </div>
      )}
      <Outlet />
    </>
  )
}
