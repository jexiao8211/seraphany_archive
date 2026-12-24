import { formatPrice } from '../utils/format'

interface OrderSummaryProps {
  subtotal: number
  /** Null while it is not known where the order goes. */
  shipping: number | null
  tax: number | null
  total: number
  unknownText?: string
}

export default function OrderSummary({
  subtotal,
  shipping,
  tax,
  total,
  unknownText = 'Worked out at checkout',
}: OrderSummaryProps) {
  const format = (charge: number | null) => (charge === null ? unknownText : formatPrice(charge))
  return (
    <dl className="order-summary">
      <dt>Subtotal</dt>
      <dd>{formatPrice(subtotal)}</dd>
      <dt>Shipping</dt>
      <dd>{shipping === 0 ? 'Free' : format(shipping)}</dd>
      <dt>Tax</dt>
      <dd>{format(tax)}</dd>
      <dt className="order-summary-total">Total</dt>
      <dd className="order-summary-total">{formatPrice(total)}</dd>
    </dl>
  )
}
