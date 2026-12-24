import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import AdminList from '../../components/admin/AdminList'
import AdminPage from '../../components/admin/AdminPage'
import FilterTabs from '../../components/admin/FilterTabs'
import SearchField from '../../components/admin/SearchField'
import { useListParams } from '../../components/admin/useListParams'
import OrderStatusBadge from '../../components/OrderStatusBadge'
import { getAdminOrders, getAdminSummary } from '../../services/api'
import { queryKeys } from '../../services/queryKeys'
import type { AdminOrder, AdminOrderFilters } from '../../types'
import { formatDate, formatPrice } from '../../utils/format'

const TABS: Array<{ value: string; label: string; filter: AdminOrderFilters }> = [
  { value: 'to-ship', label: 'To ship', filter: { status: 'CONFIRMED' } },
  { value: 'unpaid', label: 'Unpaid', filter: { status: 'PENDING' } },
  { value: 'shipped', label: 'Shipped', filter: { status: 'SHIPPED' } },
  { value: 'refunds', label: 'Refund problems', filter: { refund_problems: true } },
  { value: 'all', label: 'All', filter: {} },
]

function OrderRow({ order }: { order: AdminOrder }) {
  const count = order.items.reduce((sum, item) => sum + item.quantity, 0)
  return (
    <tr>
      <td>
        <Link to={`/admin/orders/${order.id}`} className="admin-row-title">
          #{order.id}
        </Link>
        <div className="admin-muted">{formatDate(order.created_at)}</div>
      </td>
      <td>
        <OrderStatusBadge order={order} forAdmin />
      </td>
      <td className="admin-cell-wide">
        {order.customer_name}
        <div className="admin-muted">{order.customer_email}</div>
      </td>
      <td>
        {count} {count === 1 ? 'item' : 'items'}
      </td>
      <td className="admin-cell-number">{formatPrice(order.total_amount)}</td>
    </tr>
  )
}

export default function OrdersPage() {
  const { get, page, setFilter, setPage } = useListParams()
  const search = get('search')
  const tab = TABS.find(({ value }) => value === get('show')) ?? TABS[0]

  const { data: summary } = useQuery({
    queryKey: queryKeys.admin.summary,
    queryFn: getAdminSummary,
  })
  const filters = { ...tab.filter, search: search || undefined, page }
  const orders = useQuery({
    queryKey: queryKeys.admin.orders(filters),
    queryFn: () => getAdminOrders(filters),
    placeholderData: keepPreviousData,
    staleTime: 0,
  })

  const counts: Record<string, number | undefined> = {
    'to-ship': summary?.orders_to_ship,
    refunds: summary?.refunds_to_fix,
  }

  return (
    <AdminPage title="Orders">
      <FilterTabs
        label="Which orders"
        name="show"
        tabs={TABS.map(({ value, label }) => ({ value, label, count: counts[value] }))}
      />
      <div className="admin-controls">
        <SearchField
          label="Search number, name or email"
          value={search}
          onSearch={(text) => setFilter('search', text)}
        />
      </div>
      <AdminList
        query={orders}
        items="orders"
        emptyMessage={search ? 'No orders match your search' : 'No orders here'}
        onPageChange={setPage}
      >
        {(items) => (
          <div className="admin-table-wrapper">
            <table className="admin-table admin-table-linked">
              <thead>
                <tr>
                  <th>Order</th>
                  <th>State</th>
                  <th>Customer</th>
                  <th>Items</th>
                  <th className="admin-cell-number">Total</th>
                </tr>
              </thead>
              <tbody>
                {items.map((order) => (
                  <OrderRow key={order.id} order={order} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AdminList>
    </AdminPage>
  )
}
