import type { Order } from '../types'
import { getAddressLines } from '../utils/address'
import ItemList from './ItemList'

/** What was ordered and where it goes. */
export default function OrderSections({ order }: { order: Order }) {
  return (
    <>
      <section className="card">
        <h2 className="card-title">Items</h2>
        <ItemList items={order.items.map((item) => ({ ...item, name: item.product_name }))} />
      </section>

      <section className="card">
        <h2 className="card-title">Delivery</h2>
        {order.shipping_address ? (
          <address className="shipping-address">
            {getAddressLines(order.shipping_address).map((line, index) => (
              <div key={index}>{line}</div>
            ))}
            {order.shipping_address.phone}
          </address>
        ) : (
          <p className="shipping-address">No address was saved with this order.</p>
        )}
        {order.shipping_method && <p className="shipping-method">{order.shipping_method}</p>}
      </section>
    </>
  )
}
