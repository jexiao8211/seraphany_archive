import { Link } from 'react-router-dom'
import AdminPage from '../../components/admin/AdminPage'
import OrderActions from '../../components/admin/OrderActions'
import OrderPayment from '../../components/admin/OrderPayment'
import { useAdminOrder } from '../../components/admin/useAdminOrder'
import Loading from '../../components/Loading'
import LoadError from '../../components/LoadError'
import OrderSections from '../../components/OrderSections'
import OrderStatusBadge from '../../components/OrderStatusBadge'
import { useToast } from '../../contexts/ToastContext'
import type { ShippingAddress } from '../../types'
import { getAddressLines } from '../../utils/address'
import { formatDate, formatTime } from '../../utils/format'

export default function OrderPage() {
  const { showSuccess, showError } = useToast()
  const { data: order, isLoading, error } = useAdminOrder()

  if (isLoading) return <Loading message="Loading order..." />
  if (!order) {
    return (
      <LoadError item="order" error={error} backTo="/admin/orders" backLabel="Back to Orders" />
    )
  }

  const address = order.shipping_address
  const copyAddress = async (address: ShippingAddress) => {
    try {
      await navigator.clipboard.writeText(getAddressLines(address).join('\n'))
      showSuccess('Address copied')
    } catch {
      showError('Could not copy. Please select the address instead.')
    }
  }

  return (
    <AdminPage
      title={`Order #${order.id}`}
      subtitle={
        <>
          {formatDate(order.created_at)}, {formatTime(order.created_at)}{' '}
          <OrderStatusBadge order={order} forAdmin />
        </>
      }
      actions={
        <>
          {address && (
            <button className="button secondary small" onClick={() => copyAddress(address)}>
              Copy address
            </button>
          )}
          <Link to="packing-slip" className="button secondary small">
            Packing slip
          </Link>
        </>
      }
    >
      <div className="admin-order-layout">
        <div className="card-stack">
          <OrderActions order={order} />
          <OrderSections order={order} />
        </div>
        <div className="card-stack">
          <section className="card">
            <h2 className="card-title">Customer</h2>
            <p className="admin-customer">
              {order.customer_name}
              <br />
              <a
                href={`mailto:${order.customer_email}?subject=${encodeURIComponent(`Your order #${order.id}`)}`}
                className="text-link"
              >
                {order.customer_email}
              </a>
            </p>
          </section>
          <OrderPayment order={order} />
        </div>
      </div>
    </AdminPage>
  )
}
