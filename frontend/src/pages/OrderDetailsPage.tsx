import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import Loading from '../components/Loading'
import LoadError from '../components/LoadError'
import OrderSections from '../components/OrderSections'
import OrderStatusBadge from '../components/OrderStatusBadge'
import OrderSummary from '../components/OrderSummary'
import { useToast } from '../contexts/ToastContext'
import { useOrder } from '../hooks/useOrder'
import { cancelOrder } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { OrderStatus } from '../types'
import { getErrorMessage } from '../utils/errors'
import { formatDate } from '../utils/format'

const STATUS_DESCRIPTIONS: Record<OrderStatus, string> = {
  PENDING: 'Your order is being processed.',
  CONFIRMED: 'Your order has been confirmed and is being prepared.',
  SHIPPED: 'Your order has been shipped and is on its way.',
  DELIVERED: 'Your order has been delivered.',
  CANCELLED: 'Your order has been cancelled.',
}

export default function OrderDetailsPage() {
  const queryClient = useQueryClient()
  const { showError, showSuccess } = useToast()
  const { data: order, isLoading, error } = useOrder()

  const cancel = useMutation({
    mutationFn: cancelOrder,
    onSuccess: () => showSuccess('Order cancelled'),
    onError: (err) => showError(getErrorMessage(err, 'Could not cancel the order.')),
    // Also after a failure: it usually means the order has moved on since this page loaded.
    onSettled: () => queryClient.invalidateQueries({ queryKey: queryKeys.orders.all }),
  })

  if (isLoading) return <Loading message="Loading order details..." />
  if (!order) {
    return <LoadError item="order" error={error} backTo="/orders" backLabel="Back to Orders" />
  }

  const canCancel = order.status === 'PENDING' || order.status === 'CONFIRMED'
  const handleCancel = () => {
    if (window.confirm('Are you sure you want to cancel this order?')) cancel.mutate(order.id)
  }

  return (
    <div className="page medium">
      <div className="page-header">
        <div>
          <h1>Order #{order.id}</h1>
          <p>Placed on {formatDate(order.created_at)}</p>
        </div>
        <div className="page-actions">
          <Link to="/orders" className="button secondary">
            Back to Orders
          </Link>
          {canCancel && (
            <button onClick={handleCancel} disabled={cancel.isPending} className="button danger">
              {cancel.isPending ? 'Cancelling...' : 'Cancel Order'}
            </button>
          )}
        </div>
      </div>

      <div className="card-stack">
        <section className="card">
          <h2 className="card-title">Order Status</h2>
          <div className="order-status-info">
            <OrderStatusBadge status={order.status} />
            <p>{STATUS_DESCRIPTIONS[order.status]}</p>
          </div>
        </section>
        <OrderSections order={order} />
        <section className="card">
          <h2 className="card-title">Order Summary</h2>
          <OrderSummary total={order.total_amount} />
        </section>
      </div>
    </div>
  )
}
