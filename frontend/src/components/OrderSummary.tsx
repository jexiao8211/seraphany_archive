import { formatPrice } from '../utils/format'

/** The API charges the item prices and nothing else, so shipping and tax add nothing. */
export default function OrderSummary({ total }: { total: number }) {
  return (
    <dl className="order-summary">
      <dt>Subtotal</dt>
      <dd>{formatPrice(total)}</dd>
      <dt>Shipping</dt>
      <dd>Free</dd>
      <dt>Tax</dt>
      <dd>Included</dd>
      <dt className="order-summary-total">Total</dt>
      <dd className="order-summary-total">{formatPrice(total)}</dd>
    </dl>
  )
}
