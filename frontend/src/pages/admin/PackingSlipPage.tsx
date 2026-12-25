import { Link } from 'react-router-dom'
import { useAdminOrder } from '../../components/admin/useAdminOrder'
import Loading from '../../components/Loading'
import LoadError from '../../components/LoadError'
import PageTitle from '../../components/PageTitle'
import { getAddressLines } from '../../utils/address'
import { formatDate } from '../../utils/format'

/** The paper that goes in the parcel. It has no prices, because it may be a gift. */
export default function PackingSlipPage() {
  const { data: order, isLoading, error } = useAdminOrder()

  if (isLoading) return <Loading message="Loading order..." />
  if (!order) {
    return (
      <LoadError item="order" error={error} backTo="/admin/orders" backLabel="Back to Orders" />
    )
  }

  return (
    <article className="page narrow packing-slip">
      <PageTitle>{`Packing slip #${order.id}`}</PageTitle>
      <div className="packing-slip-controls">
        <Link to={`/admin/orders/${order.id}`} className="button secondary small">
          Back to order
        </Link>
        <button className="button primary small" onClick={() => window.print()}>
          Print
        </button>
      </div>

      <p className="packing-slip-shop">Seraphany Archive</p>
      <h1>Order #{order.id}</h1>
      <p>
        {formatDate(order.created_at)}
        {order.shipping_method && ` · ${order.shipping_method}`}
      </p>

      <h2>Ship to</h2>
      {order.shipping_address ? (
        <address>
          {getAddressLines(order.shipping_address).map((line, index) => (
            <div key={index}>{line}</div>
          ))}
        </address>
      ) : (
        <p>No address was saved with this order.</p>
      )}

      <table className="packing-slip-items">
        <thead>
          <tr>
            <th>Item</th>
            <th>Quantity</th>
          </tr>
        </thead>
        <tbody>
          {order.items.map((item) => (
            <tr key={item.id}>
              <td>{item.product_name}</td>
              <td>{item.quantity}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </article>
  )
}
