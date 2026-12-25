import type { Order } from '../types'
import { formatDate } from '../utils/format'

interface Step {
  label: string
  isDone: boolean
  date: string | null
}

const RANKS = { PENDING: 0, CONFIRMED: 1, SHIPPED: 2, DELIVERED: 3 }

function getSteps(order: Order): Step[] {
  const { status, created_at, paid_at, shipped_at, delivered_at, cancelled_at } = order
  const placed = { label: 'Placed', isDone: true, date: created_at }
  if (status === 'CANCELLED') {
    return [
      placed,
      ...(paid_at ? [{ label: 'Paid', isDone: true, date: paid_at }] : []),
      { label: 'Cancelled', isDone: true, date: cancelled_at },
    ]
  }
  // Orders from the first version have no dates, and could be confirmed without being paid.
  const rank = RANKS[status]
  const isPaid = rank > 1 || (rank === 1 && order.payment_status !== 'UNPAID')
  return [
    placed,
    { label: 'Paid', isDone: isPaid, date: paid_at },
    { label: 'Shipped', isDone: rank >= 2, date: shipped_at },
    { label: 'Delivered', isDone: rank >= 3, date: delivered_at },
  ]
}

/** How far along an order is. */
export default function OrderProgress({ order }: { order: Order }) {
  const steps = getSteps(order)
  const current = steps.filter((step) => step.isDone).at(-1)
  return (
    <ol className="order-progress" aria-label="Progress">
      {steps.map((step) => (
        <li
          key={step.label}
          className={step.isDone ? 'done' : ''}
          aria-current={step === current ? 'step' : undefined}
        >
          {step.label}
          {step.date && <time dateTime={step.date}>{formatDate(step.date)}</time>}
        </li>
      ))}
    </ol>
  )
}
