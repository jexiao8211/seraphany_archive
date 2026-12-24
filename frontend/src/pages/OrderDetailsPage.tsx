import { useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import BuyAgainButton from '../components/BuyAgainButton'
import { FormError } from '../components/FormMessage'
import Loading from '../components/Loading'
import LoadError from '../components/LoadError'
import OrderProgress from '../components/OrderProgress'
import OrderSections from '../components/OrderSections'
import OrderStatusBadge from '../components/OrderStatusBadge'
import OrderSummary from '../components/OrderSummary'
import PageTitle from '../components/PageTitle'
import PayButton from '../components/PayButton'
import { useToast } from '../contexts/ToastContext'
import { useOrder } from '../hooks/useOrder'
import { usePaymentCheck } from '../hooks/usePaymentCheck'
import { useRefreshOrders } from '../hooks/useRefreshOrders'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { cancelOrder } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { Order } from '../types'
import { formatDate, formatPrice, formatTime } from '../utils/format'

function describe(order: Order): string {
  if (order.payment_status === 'REFUND_PENDING') return 'Your money is on its way back to you.'
  if (order.payment_status === 'REFUNDED') return 'We have refunded your payment.'
  if (order.payment_status === 'REFUND_FAILED') {
    return 'Your refund is taking longer than usual. We are looking into it.'
  }
  switch (order.status) {
    case 'CANCELLED':
      return 'You were not charged.'
    case 'DELIVERED':
      return 'Your order has arrived.'
    case 'SHIPPED':
      return 'Your order is on its way.'
    case 'CONFIRMED':
      if (order.payment_status === 'PAID') return 'We are getting your order ready.'
  }
  if (order.can_pay && order.expires_at) {
    return `Your items are held until ${formatTime(order.expires_at)}.`
  }
  return order.expires_at && order.status === 'PENDING'
    ? 'The time to pay has run out, so this order will be cancelled.'
    : 'We will be in touch about payment.'
}

function Tracking({ order: { carrier, tracking_number, tracking_url } }: { order: Order }) {
  if (!carrier && !tracking_number) return null
  const text = [carrier, tracking_number].filter(Boolean).join(' ')
  return (
    <p className="order-tracking">
      Tracking:{' '}
      {tracking_url ? (
        <a href={tracking_url} target="_blank" rel="noreferrer" className="text-link">
          {text}
          <span className="visually-hidden"> (opens in a new tab)</span>
        </a>
      ) : (
        text
      )}
    </p>
  )
}

export default function OrderDetailsPage() {
  const queryClient = useQueryClient()
  const refreshOrders = useRefreshOrders()
  const { showSuccess } = useToast()
  const { data: order, isLoading, error } = useOrder()
  const payment = usePaymentCheck(order)

  const cancel = useSingleMutation({
    mutationFn: cancelOrder,
    onSuccess: (cancelled) => {
      queryClient.setQueryData(queryKeys.orders.detail(cancelled.id), cancelled)
      showSuccess('Order cancelled')
    },
    // Also after a failure: it usually means the order has moved on since this page loaded.
    onSettled: refreshOrders,
  })

  if (isLoading) return <Loading />
  if (!order) {
    return <LoadError item="order" error={error} backTo="/orders" backLabel="Your orders" />
  }

  const handleCancel = () => {
    const refund =
      order.payment_status === 'PAID' ? ` We will refund ${formatPrice(order.total_amount)}.` : ''
    if (window.confirm(`Cancel this order?${refund}`)) cancel.mutate(order.id)
  }

  const renderStatus = () => {
    if (payment.isChecking) return <p>Checking your payment…</p>
    if (payment.isLate) {
      return <p>We have not heard about your payment yet. This can take a moment.</p>
    }
    return (
      <>
        {payment.isThanks && <h2 className="order-thanks">Thank you!</h2>}
        <OrderStatusBadge order={order} />
        <p>{describe(order)}</p>
      </>
    )
  }

  return (
    <div className="page medium">
      <PageTitle>{`Order #${order.id}`}</PageTitle>
      <div className="page-header">
        <div>
          <h1>Order #{order.id}</h1>
          <p>Placed on {formatDate(order.created_at)}</p>
        </div>
        <Link to="/orders" className="text-link">
          Your orders
        </Link>
      </div>

      <div className="card-stack">
        <section className="card order-status" aria-label="Status">
          <div role="status">{renderStatus()}</div>
          {payment.isLate && (
            <div>
              {!payment.isCheckingAgain && (
                <FormError
                  error={payment.error}
                  fallback="Could not reach the shop. Please try again."
                />
              )}
              <button
                onClick={() => payment.checkAgain()}
                disabled={payment.isCheckingAgain}
                className="button primary"
              >
                {payment.isCheckingAgain ? 'Checking…' : 'Check again'}
              </button>
            </div>
          )}
          {order.can_pay && !payment.isChecking && !payment.isLate && <PayButton order={order} />}
          {order.status === 'CANCELLED' && <BuyAgainButton order={order} />}
          <Tracking order={order} />
          <OrderProgress order={order} />
        </section>

        <OrderSections order={order} />

        <section className="card" aria-label="Total">
          <OrderSummary
            subtotal={order.subtotal}
            shipping={order.shipping_amount}
            tax={order.tax_amount}
            total={order.total_amount}
          />
        </section>

        <div className="order-cancel">
          <FormError
            error={cancel.error}
            fallback="Could not cancel the order. Please try again."
          />
          {order.can_cancel && !payment.isChecking && (
            <button onClick={handleCancel} disabled={cancel.isPending} className="text-link">
              {cancel.isPending ? 'Cancelling…' : 'Cancel this order'}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
