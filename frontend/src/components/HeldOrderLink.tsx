import { Link } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { useOrders } from '../hooks/useOrder'

/** Items can look sold out because the customer's own unpaid order is holding them. */
export default function HeldOrderLink({ productId }: { productId: number }) {
  const { user } = useAuth()
  const { data: orders } = useOrders(1, { enabled: !!user })
  const order = orders?.items.find(
    ({ can_pay, items }) => can_pay && items.some((item) => item.product_id === productId)
  )
  if (!user || !order) return null
  return (
    <Link to={`/orders/${order.id}`} className="text-link">
      Held for you in order #{order.id}
    </Link>
  )
}
