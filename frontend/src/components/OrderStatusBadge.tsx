import type { Order, OrderStatus, PaymentStatus } from '../types'

const STATUS_WORDS: Record<OrderStatus, string> = {
  PENDING: 'Unpaid',
  CONFIRMED: 'Paid',
  SHIPPED: 'Shipped',
  DELIVERED: 'Delivered',
  CANCELLED: 'Cancelled',
}

const REFUND_WORDS: Partial<Record<PaymentStatus, string>> = {
  REFUND_PENDING: 'Refund on its way',
  REFUNDED: 'Refunded',
  REFUND_FAILED: 'Refund delayed',
}

const ADMIN_REFUND_WORDS: typeof REFUND_WORDS = {
  ...REFUND_WORDS,
  REFUND_PENDING: 'To refund',
  REFUND_FAILED: 'Refund failed',
}

interface OrderStatusBadgeProps {
  order: Pick<Order, 'status' | 'payment_status'>
  forAdmin?: boolean
}

export default function OrderStatusBadge({ order, forAdmin = false }: OrderStatusBadgeProps) {
  const { status, payment_status } = order
  // Orders from the first version could be confirmed without being paid.
  const shown = status === 'CONFIRMED' && payment_status === 'UNPAID' ? 'PENDING' : status
  const refund = (forAdmin ? ADMIN_REFUND_WORDS : REFUND_WORDS)[payment_status]
  return (
    <span className="badges">
      <span className={`badge ${shown.toLowerCase()}`}>{STATUS_WORDS[shown]}</span>
      {refund && <span className="badge">{refund}</span>}
    </span>
  )
}
