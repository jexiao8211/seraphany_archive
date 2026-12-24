import { useEffect } from 'react'
import { useRefreshOrders } from '../hooks/useRefreshOrders'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { startPayment } from '../services/api'
import type { Order } from '../types'
import { FormError } from './FormMessage'

/** Takes the customer to the payment page of an unpaid order. */
export default function PayButton({ order, size = '' }: { order: Order; size?: 'small' | '' }) {
  const refreshOrders = useRefreshOrders()
  const pay = useSingleMutation({
    mutationFn: () => startPayment(order.id),
    onSuccess: (url) => window.location.assign(url),
    // It usually means that the order was paid, or cancelled, since this page loaded.
    onError: refreshOrders,
  })
  const { reset } = pay

  // Back from the payment page can show this page exactly as it was left, with the button off.
  useEffect(() => {
    const handlePageShow = (event: PageTransitionEvent) => {
      if (!event.persisted) return
      reset()
      refreshOrders()
    }
    window.addEventListener('pageshow', handlePageShow)
    return () => window.removeEventListener('pageshow', handlePageShow)
  }, [reset, refreshOrders])

  return (
    <div>
      <FormError error={pay.error} fallback="Could not open the payment page. Please try again." />
      <button
        onClick={() => pay.mutate()}
        disabled={pay.isPending || pay.isSuccess}
        className={`button primary ${size}`}
      >
        {pay.isPending || pay.isSuccess ? 'One moment…' : 'Pay now'}
        <span className="visually-hidden"> for order #{order.id}</span>
      </button>
    </div>
  )
}
