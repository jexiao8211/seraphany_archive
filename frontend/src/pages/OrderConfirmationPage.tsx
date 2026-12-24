import { Link } from 'react-router-dom'
import Loading from '../components/Loading'
import LoadError from '../components/LoadError'
import OrderSections from '../components/OrderSections'
import OrderStatusBadge from '../components/OrderStatusBadge'
import { useOrder } from '../hooks/useOrder'
import { formatDate, formatPrice } from '../utils/format'

export default function OrderConfirmationPage() {
  const { data: order, isLoading, error } = useOrder()

  if (isLoading) return <Loading message="Loading order details..." />
  if (!order) {
    return <LoadError item="order" error={error} backTo="/orders" backLabel="View Your Orders" />
  }

  return (
    <div className="page narrow">
      <div className="order-confirmation-header">
        <h1>Order Confirmed!</h1>
        <p>Thank you for your purchase. Your order has been placed successfully.</p>
      </div>

      <div className="card-stack">
        <section className="card">
          <h2 className="card-title">Order Details</h2>
          <dl className="order-facts">
            <dt>Order Number:</dt>
            <dd>#{order.id}</dd>
            <dt>Order Date:</dt>
            <dd>{formatDate(order.created_at)}</dd>
            <dt>Status:</dt>
            <dd>
              <OrderStatusBadge status={order.status} />
            </dd>
            <dt>Total:</dt>
            <dd className="order-total">{formatPrice(order.total_amount)}</dd>
          </dl>
        </section>
        <OrderSections order={order} />
        <div className="page-actions">
          <Link to="/orders" className="button primary">
            View Order History
          </Link>
          <Link to="/products" className="button secondary">
            Continue Shopping
          </Link>
        </div>
      </div>
    </div>
  )
}
