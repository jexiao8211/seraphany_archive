import { Link, useSearchParams } from 'react-router-dom'
import ErrorState from '../components/ErrorState'
import ItemList from '../components/ItemList'
import Loading from '../components/Loading'
import OrderStatusBadge from '../components/OrderStatusBadge'
import PageTitle from '../components/PageTitle'
import Pagination from '../components/Pagination'
import PayButton from '../components/PayButton'
import { useOrders } from '../hooks/useOrder'
import type { Order } from '../types'
import { getErrorMessage } from '../utils/errors'
import { formatDate, formatPrice } from '../utils/format'

function OrderCard({ order }: { order: Order }) {
  return (
    <article className="order-card">
      <header className="order-card-header">
        <div>
          <h2>
            <Link to={`/orders/${order.id}`}>Order #{order.id}</Link>
          </h2>
          <p>{formatDate(order.created_at)}</p>
        </div>
        <OrderStatusBadge order={order} />
      </header>
      <ItemList items={order.items.map((item) => ({ ...item, name: item.product_name }))} />
      <footer className="order-card-footer">
        <p className="order-total">{formatPrice(order.total_amount)}</p>
        <Link to={`/orders/${order.id}`} className="button secondary small">
          View<span className="visually-hidden"> order #{order.id}</span>
        </Link>
        {order.can_pay && <PayButton order={order} size="small" />}
      </footer>
    </article>
  )
}

export default function OrdersPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const page = Math.max(1, Math.floor(Number(searchParams.get('page'))) || 1)
  const { data: orders, error, refetch } = useOrders(page)

  const goTo = (next: number) => {
    setSearchParams(next === 1 ? {} : { page: String(next) })
    window.scrollTo(0, 0)
  }

  const renderOrders = () => {
    if (!orders) {
      if (!error) return <Loading />
      return (
        <ErrorState
          title="Could not load your orders"
          message={getErrorMessage(error, 'Please check your connection.')}
        >
          <button onClick={() => refetch()} className="button primary">
            Try again
          </button>
        </ErrorState>
      )
    }
    if (orders.total === 0) {
      return (
        <div className="empty-state">
          <h2>No orders yet</h2>
          <Link to="/products" className="button primary">
            Go to the shop
          </Link>
        </div>
      )
    }
    return (
      <>
        <div className="card-stack">
          {orders.items.map((order) => (
            <OrderCard key={order.id} order={order} />
          ))}
        </div>
        <Pagination page={page} limit={orders.limit} total={orders.total} onChange={goTo} />
      </>
    )
  }

  return (
    <div className="page medium">
      <PageTitle>Your orders</PageTitle>
      <div className="page-header">
        <h1>Your orders</h1>
      </div>
      {renderOrders()}
    </div>
  )
}
