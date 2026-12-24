import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { FormError } from '../components/FormMessage'
import Loading from '../components/Loading'
import LoadError from '../components/LoadError'
import PageTitle from '../components/PageTitle'
import { useRefreshOrders } from '../hooks/useRefreshOrders'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { finishDemoPayment, getDemoPayment } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import { formatPrice } from '../utils/format'

/** Stands in for the payment company's page while the shop is being tried out. */
export default function DemoPaymentPage() {
  const { sessionId = '' } = useParams()
  const navigate = useNavigate()
  const refreshOrders = useRefreshOrders()
  const { data: order, error } = useQuery({
    queryKey: queryKeys.orders.demoPayment(sessionId),
    queryFn: () => getDemoPayment(sessionId),
    staleTime: 0,
  })

  const finish = useSingleMutation({
    mutationFn: (outcome: 'pay' | 'decline') => finishDemoPayment(sessionId, outcome),
    onSuccess: ({ id }) => navigate(`/orders/${id}?payment=done`, { replace: true }),
    onSettled: refreshOrders,
  })
  const isBusy = finish.isPending || finish.isSuccess

  if (error && !order) {
    return <LoadError item="payment" error={error} backTo="/orders" backLabel="Your orders" />
  }
  if (!order) return <Loading />

  return (
    <div className="page demo-payment">
      <PageTitle>Pretend payment</PageTitle>
      <div className="card">
        <h1 className="card-title">Pretend payment</h1>
        <p>This page is for trying out the shop. No card is needed and no money moves.</p>
        <p className="demo-payment-amount">{formatPrice(order.total_amount)}</p>
        <FormError
          error={finish.error}
          fallback="The payment did not go through. Please try again."
        />
        {order.can_pay ? (
          <div className="demo-payment-actions">
            <button
              onClick={() => finish.mutate('pay')}
              disabled={isBusy}
              className="button primary block"
            >
              Pay
            </button>
            <button
              onClick={() => finish.mutate('decline')}
              disabled={isBusy}
              className="button secondary block"
            >
              Decline
            </button>
          </div>
        ) : (
          <p>
            {order.status === 'CANCELLED'
              ? 'This order was cancelled.'
              : 'There is nothing to pay.'}
          </p>
        )}
        <Link to={`/orders/${order.id}`} className="text-link">
          Back to order #{order.id}
        </Link>
      </div>
    </div>
  )
}
