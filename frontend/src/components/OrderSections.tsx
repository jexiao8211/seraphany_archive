import type { Order } from '../types'
import { formatPrice } from '../utils/format'

/** The parts of an order that its confirmation and details pages both show. */
export default function OrderSections({ order }: { order: Order }) {
  const address = order.shipping_address
  return (
    <>
      <section className="card">
        <h2 className="card-title">Items Ordered</h2>
        <div className="order-items">
          {order.items.map((item) => (
            <div key={item.id} className="order-item">
              <div>
                <h3 className="order-item-name">{item.product_name}</h3>
                <p>{formatPrice(item.price)} each</p>
              </div>
              <p>Qty: {item.quantity}</p>
              <p className="order-item-total">{formatPrice(item.price * item.quantity)}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="card">
        <h2 className="card-title">Shipping Address</h2>
        {address ? (
          <address className="shipping-address">
            {address.street}
            <br />
            {address.city}, {address.state} {address.zip_code}
            <br />
            {address.country}
          </address>
        ) : (
          <p>No shipping address was saved with this order.</p>
        )}
      </section>
    </>
  )
}
