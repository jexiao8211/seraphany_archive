import { formatPrice } from '../utils/format'

interface OrderSummaryProps {
  subtotal: number
  /** Null while it is not known where the order goes. */
  shipping_amount: number | null
  tax_amount: number | null
  total_amount: number
  unknownText?: string
}

export default function OrderSummary({
  subtotal,
  shipping_amount,
  tax_amount,
  total_amount,
  unknownText = 'Worked out at checkout',
}: OrderSummaryProps) {
  const format = (charge: number | null) => (charge === null ? unknownText : formatPrice(charge))
  return (
    <dl className="order-summary">
      <dt>Subtotal</dt>
      <dd>{formatPrice(subtotal)}</dd>
      <dt>Shipping</dt>
      <dd>{shipping_amount === 0 ? 'Free' : format(shipping_amount)}</dd>
      <dt>Tax</dt>
      <dd>{format(tax_amount)}</dd>
      <dt className="order-summary-total">Total</dt>
      <dd className="order-summary-total">{formatPrice(total_amount)}</dd>
    </dl>
  )
}
