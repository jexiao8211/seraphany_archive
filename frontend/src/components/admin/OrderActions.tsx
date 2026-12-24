import { useQueryClient } from '@tanstack/react-query'
import { useRef } from 'react'
import { useToast } from '../../contexts/ToastContext'
import {
  cancelOrderAsAdmin,
  markOrderDelivered,
  markOrderPaid,
  retryRefund,
  shipOrder,
} from '../../services/api'
import { queryKeys } from '../../services/queryKeys'
import type { AdminOrder, Shipment } from '../../types'
import { formatDate, formatPrice, formatTime } from '../../utils/format'
import { FormError } from '../FormMessage'
import ShipForm from './ShipForm'
import { useAdminMutation } from './useAdminMutation'

function getHeading(order: AdminOrder, needsManualRefund: boolean): string {
  if (needsManualRefund) return 'Pay the customer back'
  switch (order.status) {
    case 'PENDING':
      return 'Waiting for payment'
    case 'CONFIRMED':
      return 'Ready to ship'
    case 'SHIPPED':
      return 'On its way'
    case 'DELIVERED':
      return 'Delivered'
    case 'CANCELLED':
      return 'Cancelled'
  }
}

function describeCancelling(order: AdminOrder): string {
  const start = `Cancel order #${order.id}? The items go back on sale and ${order.customer_name} gets an email.`
  if (order.payment_status !== 'PAID') return start
  const amount = formatPrice(order.total_amount)
  return order.payment_provider === 'manual'
    ? `${start} You then have to pay back the ${amount} yourself.`
    : `${start} The ${amount} is refunded.`
}

/** What an admin can do with an order: the next step first, everything else behind a click. */
export default function OrderActions({ order }: { order: AdminOrder }) {
  const queryClient = useQueryClient()
  const { showSuccess } = useToast()
  const headingRef = useRef<HTMLHeadingElement>(null)

  // One mutation for every action, so that two can't run at once.
  const action = useAdminMutation({
    mutationFn: ({ run }: { run: () => Promise<AdminOrder>; done: string }) => run(),
    changes: [queryKeys.orders.all, queryKeys.products.all],
    onSuccess: (updated, { done }) => {
      queryClient.setQueryData(queryKeys.admin.order(updated.id), updated)
      showSuccess(done)
      headingRef.current?.focus() // the button that was pressed may be gone
    },
  })
  const { isPending } = action

  const ship = (done: string) => (shipment: Shipment) =>
    action.mutate({ run: () => shipOrder(order.id, shipment), done })

  const handlePaid = () => {
    if (window.confirm(`Mark order #${order.id} as paid? Only do this when you have the money.`)) {
      action.mutate({ run: () => markOrderPaid(order.id), done: 'Marked as paid' })
    }
  }

  const handleCancel = () => {
    if (window.confirm(describeCancelling(order))) {
      action.mutate({ run: () => cancelOrderAsAdmin(order.id), done: 'Order cancelled' })
    }
  }

  const failedRefund = order.refunds.find(({ status }) => status === 'FAILED')
  const needsManualRefund =
    order.payment_provider === 'manual' && order.payment_status === 'REFUND_PENDING'
  const canMarkPaid = order.payment_status === 'UNPAID' && order.status !== 'CANCELLED'

  return (
    <section className="card">
      <h2 className="card-title admin-next-step" ref={headingRef} tabIndex={-1}>
        {getHeading(order, needsManualRefund)}
      </h2>

      <FormError error={action.error} fallback="That did not work. Please try again." />

      {order.status === 'CANCELLED' && order.cancelled_at && (
        <p>
          {needsManualRefund ? 'Cancelled on' : 'On'} {formatDate(order.cancelled_at)}
        </p>
      )}

      {failedRefund && (
        <div className="admin-problem">
          <p>
            The refund of {formatPrice(failedRefund.amount)} failed
            {failedRefund.error && `: ${failedRefund.error}`}
          </p>
          <button
            className="button primary"
            disabled={isPending}
            onClick={() =>
              action.mutate({ run: () => retryRefund(order.id), done: 'Refund requested again' })
            }
          >
            Retry refund
          </button>
        </div>
      )}

      {needsManualRefund && (
        <>
          <p>
            {order.customer_name} paid {formatPrice(order.total_amount)} outside the website, so it
            can't be refunded from here.
          </p>
          <button
            className="button primary"
            disabled={isPending}
            onClick={() =>
              action.mutate({ run: () => retryRefund(order.id), done: 'Refund recorded' })
            }
          >
            I have paid it back
          </button>
        </>
      )}

      {order.status === 'PENDING' && order.expires_at && (
        <p>
          The items are held until {formatDate(order.expires_at)}, {formatTime(order.expires_at)}.
          Then the order is cancelled.
        </p>
      )}

      {order.status === 'CONFIRMED' && (
        <>
          {canMarkPaid && <p className="form-error">This order has not been paid.</p>}
          <ShipForm
            order={order}
            submitLabel="Mark as shipped"
            hint="The customer gets an email with these details."
            isSaving={isPending}
            onSubmit={ship('Marked as shipped')}
          />
        </>
      )}

      {(order.status === 'SHIPPED' || order.status === 'DELIVERED') && <Tracking order={order} />}

      {order.status === 'SHIPPED' && (
        <>
          <button
            className="button primary"
            disabled={isPending}
            onClick={() =>
              action.mutate({
                run: () => markOrderDelivered(order.id),
                done: 'Marked as delivered',
              })
            }
          >
            Mark as delivered
          </button>
          {/* The key closes it again once the correction is saved. */}
          <details key={`${order.carrier} ${order.tracking_number}`} className="admin-more">
            <summary>Correct the tracking</summary>
            <ShipForm
              order={order}
              submitLabel="Save tracking"
              hint="The customer sees it on their order page. No new email is sent."
              isSaving={isPending}
              onSubmit={ship('Tracking saved')}
            />
          </details>
        </>
      )}

      {(canMarkPaid || order.can_cancel) && (
        <details className="admin-more">
          <summary>More actions</summary>
          {canMarkPaid && (
            <div className="admin-more-action">
              <button className="button secondary small" disabled={isPending} onClick={handlePaid}>
                Mark as paid
              </button>
              <p className="form-hint">
                Only for money that arrived another way, such as cash or a bank transfer.
              </p>
            </div>
          )}
          {order.can_cancel && (
            <button className="button danger small" disabled={isPending} onClick={handleCancel}>
              {order.payment_status === 'PAID' ? 'Cancel and refund' : 'Cancel order'}
            </button>
          )}
        </details>
      )}
    </section>
  )
}

function Tracking({ order }: { order: AdminOrder }) {
  const name = [order.carrier, order.tracking_number].filter(Boolean).join(' ')
  return (
    <p>
      {order.shipped_at && `Shipped on ${formatDate(order.shipped_at)}`}
      {order.delivered_at && `, delivered on ${formatDate(order.delivered_at)}`}
      {name && (
        <>
          <br />
          {order.tracking_url ? (
            <a href={order.tracking_url} target="_blank" rel="noreferrer" className="text-link">
              {name}
            </a>
          ) : (
            name
          )}
        </>
      )}
    </p>
  )
}
