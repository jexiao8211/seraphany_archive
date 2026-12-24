import type { OrderStatus } from '../types'

export default function OrderStatusBadge({ status }: { status: OrderStatus }) {
  return <span className={`badge ${status.toLowerCase()}`}>{status}</span>
}
