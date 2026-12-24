import type { Order } from '../types'

/** Carrier and tracking number, linked to the carrier's page if it is known. */
export default function TrackingLink({ order }: { order: Order }) {
  const text = [order.carrier, order.tracking_number].filter(Boolean).join(' ')
  if (!order.tracking_url) return text
  return (
    <a href={order.tracking_url} target="_blank" rel="noreferrer" className="text-link">
      {text}
      <span className="visually-hidden"> (opens in a new tab)</span>
    </a>
  )
}
