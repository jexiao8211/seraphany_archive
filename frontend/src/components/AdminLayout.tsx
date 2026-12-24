import { useQuery } from '@tanstack/react-query'
import { NavLink, Outlet } from 'react-router-dom'
import { getAdminSummary } from '../services/api'
import { queryKeys } from '../services/queryKeys'

const REFRESH_MS = 60_000

/** The admin pages' tabs. A number on a tab is how many things there need attention. */
export default function AdminLayout() {
  const { data: summary } = useQuery({
    queryKey: queryKeys.admin.summary,
    queryFn: getAdminSummary,
    staleTime: 0,
    refetchInterval: REFRESH_MS,
  })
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
      <Outlet />
    </>
  )
}
