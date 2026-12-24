import type { AdminOrder } from '../../types'
import { formatDate, formatPrice } from '../../utils/format'
import OrderSummary from '../OrderSummary'

const PROVIDERS: Record<string, string> = {
  stripe: 'Stripe',
  demo: 'Pretend payment',
  manual: 'Outside the website',
}

const REFUND_STATES = {
  QUEUED: 'waiting to be sent',
  PROCESSING: 'on its way',
  SUCCEEDED: 'refunded',
  FAILED: 'refund failed',
}

/** What was charged, how it was paid, and what went back. */
export default function OrderPayment({ order }: { order: AdminOrder }) {
  const { payment_provider: provider, payment_ref: reference } = order
  return (
    <section className="card">
      <h2 className="card-title">Payment</h2>
      <OrderSummary
        subtotal={order.subtotal}
        shipping={order.shipping_amount}
        tax={order.tax_amount}
        total={order.total_amount}
      />
      <div className="admin-payment">
        {order.payment_status === 'UNPAID' ? (
          <p>Not paid</p>
        ) : (
          <p>
            Paid{order.paid_at && ` on ${formatDate(order.paid_at)}`}
            {provider && ` · ${PROVIDERS[provider] ?? provider}`}
            {reference && <span className="admin-reference">{reference}</span>}
          </p>
        )}
        {order.refunds.map((refund) => (
          <p key={refund.id}>
            {formatPrice(refund.amount)} {REFUND_STATES[refund.status]}
            {refund.error && <span className="form-error">{refund.error}</span>}
          </p>
        ))}
        {order.refunds.length === 0 && order.payment_status === 'REFUNDED' && <p>Paid back</p>}
      </div>
    </section>
  )
}
