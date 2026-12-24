import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import ErrorState from '../components/ErrorState'
import Loading from '../components/Loading'
import OrderStatusBadge from '../components/OrderStatusBadge'
import { getUserOrders } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { Order } from '../types'
import { formatDate, formatPrice } from '../utils/format'

const PREVIEW_ITEMS = 3

function OrderCard({ order }: { order: Order }) {
  const hiddenItems = order.items.length - PREVIEW_ITEMS
  return (
    <article className="order-card">
      <header className="order-card-header">
        <div>
          <h2>Order #{order.id}</h2>
          <p>Placed on {formatDate(order.created_at)}</p>
        </div>
        <OrderStatusBadge status={order.status} />
      </header>

      <div className="order-card-content">
        <div className="order-card-items">
          <h3>Items ({order.items.length})</h3>
          {order.items.slice(0, PREVIEW_ITEMS).map((item) => (
            <div key={item.id} className="order-card-item">
              <span>{item.product_name}</span>
              <span className="order-card-quantity">Qty: {item.quantity}</span>
              <span>{formatPrice(item.price)}</span>
            </div>
          ))}
          {hiddenItems > 0 && <p className="order-card-more">+{hiddenItems} more</p>}
        </div>
        <div>
          Total: <span className="order-total">{formatPrice(order.total_amount)}</span>
        </div>
      </div>

      <footer className="order-card-footer">
        <Link to={`/orders/${order.id}`} className="button primary small">
          View Details
        </Link>
      </footer>
    </article>
  )
}

export default function OrdersPage() {
  const { data: orders, isError } = useQuery({
    queryKey: queryKeys.orders.list(),
    queryFn: getUserOrders,
  })

  const renderOrders = () => {
    if (!orders) {
      if (!isError) return <Loading message="Loading your orders..." />
      return (
        <ErrorState title="Could not load your orders" message="Please try again in a moment." />
      )
    }
    if (orders.length === 0) {
      return (
        <div className="empty-state">
          <h2>No orders yet</h2>
          <p>Start shopping to see your orders here.</p>
        </div>
      )
    }
    return (
      <div className="card-stack">
        {orders.map((order) => (
          <OrderCard key={order.id} order={order} />
        ))}
      </div>
    )
  }

  return (
    <div className="page medium">
      <div className="page-header">
        <h1>Your Orders</h1>
        <Link to="/products" className="button primary">
          Continue Shopping
        </Link>
      </div>
      {renderOrders()}
    </div>
  )
}
