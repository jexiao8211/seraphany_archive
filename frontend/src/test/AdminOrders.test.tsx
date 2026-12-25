import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { beforeEach, expect, it, vi } from 'vitest'
import AdminLayout from '../components/AdminLayout'
import OrderPage from '../pages/admin/OrderPage'
import OrdersPage from '../pages/admin/OrdersPage'
import PackingSlipPage from '../pages/admin/PackingSlipPage'
import * as api from '../services/api'
import type { AdminOrder } from '../types'
import { address, makeOrder, makePage, refusal, renderApp } from './helpers'

vi.mock('../services/api')

const makeAdminOrder = (overrides: Partial<AdminOrder> = {}): AdminOrder => ({
  ...makeOrder({ status: 'CONFIRMED', payment_status: 'PAID', can_pay: false }),
  customer_name: 'Jane Doe',
  customer_email: 'jane@example.com',
  payment_provider: 'stripe',
  payment_ref: 'pi_1',
  can_mark_paid: false,
  needs_manual_refund: false,
  refunds: [],
  ...overrides,
})

const summary = { orders_to_ship: 1, refunds_to_fix: 0, new_messages: 0, failed_emails: 0 }

function renderOrder(order: AdminOrder, page = <OrderPage />) {
  vi.mocked(api.getAdminOrder).mockResolvedValue(order)
  renderApp(
    <Routes>
      <Route path="/admin/orders/:id" element={page} />
    </Routes>,
    { path: '/admin/orders/7' }
  )
}

beforeEach(() => {
  vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('not logged in'))
  vi.mocked(api.getShopConfig).mockResolvedValue({
    payments: 'stripe',
    countries: ['US'],
    carriers: ['UPS'],
  })
  vi.mocked(api.getAdminSummary).mockResolvedValue(summary)
})

it('lists the orders to ship first, and other ones by the address', async () => {
  vi.mocked(api.getAdminOrders).mockResolvedValue(makePage([makeAdminOrder()]))
  renderApp(<OrdersPage />)
  expect(await screen.findByRole('link', { name: '#7' })).toBeInTheDocument()
  expect(api.getAdminOrders).toHaveBeenLastCalledWith(
    expect.objectContaining({ status: 'CONFIRMED', page: 1 })
  )
  await userEvent.click(screen.getByRole('link', { name: 'Refund problems' }))
  await waitFor(() =>
    expect(api.getAdminOrders).toHaveBeenLastCalledWith({
      refund_problems: true,
      search: undefined,
      page: 1,
    })
  )
})

it('ships with a carrier that is not in the list', async () => {
  const shipped = makeAdminOrder({ status: 'SHIPPED', can_cancel: false })
  vi.mocked(api.shipOrder).mockResolvedValue(shipped)
  renderOrder(makeAdminOrder())
  await userEvent.selectOptions(await screen.findByLabelText('Carrier'), 'Other')
  await userEvent.type(screen.getByLabelText('Carrier name'), 'Pony Express')
  vi.mocked(api.getAdminOrder).mockResolvedValue(shipped)
  await userEvent.click(screen.getByRole('button', { name: 'Mark as shipped' }))
  expect(api.shipOrder).toHaveBeenCalledWith(7, {
    carrier: 'Pony Express',
    tracking_number: '',
  })
  expect(await screen.findByRole('button', { name: 'Mark as delivered' })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /cancel/i })).not.toBeInTheDocument()
})

it('says why an action was refused and shows what the order is now', async () => {
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  vi.mocked(api.cancelOrderAsAdmin).mockRejectedValue(refusal('Already sent'))
  renderOrder(makeAdminOrder())
  await screen.findByText('Ready to ship')
  vi.mocked(api.getAdminOrder).mockResolvedValue(
    makeAdminOrder({ status: 'SHIPPED', can_cancel: false })
  )
  await userEvent.click(screen.getByRole('button', { name: 'Cancel and refund', hidden: true }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Already sent')
  expect(await screen.findByText('On its way')).toBeInTheDocument()
})

it('offers to retry a refund that failed, with the reason', async () => {
  const cancelled = makeAdminOrder({ status: 'CANCELLED', can_cancel: false })
  vi.mocked(api.retryRefund).mockResolvedValue(cancelled)
  renderOrder({
    ...cancelled,
    payment_status: 'REFUND_FAILED',
    refunds: [{ id: 1, amount: 120, status: 'FAILED', error: 'Card closed' }],
  })
  expect(await screen.findByText(/\$120\.00 failed: Card closed/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Retry refund' }))
  expect(api.retryRefund).toHaveBeenCalledWith(7)
})

it('asks for word that a payment made outside the website was paid back', async () => {
  const order = makeAdminOrder({
    status: 'CANCELLED',
    can_cancel: false,
    payment_status: 'REFUND_PENDING',
    payment_provider: 'manual',
    needs_manual_refund: true,
  })
  vi.mocked(api.markOrderRefunded).mockResolvedValue({ ...order, payment_status: 'REFUNDED' })
  renderOrder(order)
  await userEvent.click(await screen.findByRole('button', { name: 'I have paid it back' }))
  expect(api.markOrderRefunded).toHaveBeenCalledWith(7)
})

it('prints a packing slip without prices', async () => {
  renderOrder(makeAdminOrder({ shipping_address: address }), <PackingSlipPage />)
  expect(await screen.findByText('Silk Dress')).toBeInTheDocument()
  expect(screen.getByText('New York, NY 10001')).toBeInTheDocument()
  expect(screen.queryByText(/\$/)).not.toBeInTheDocument()
})

it('writes to the customer only, whatever their address looks like', async () => {
  renderOrder(makeAdminOrder({ customer_email: 'jane?bcc=x%y@example.com' }))
  expect(await screen.findByRole('link', { name: 'jane?bcc=x%y@example.com' })).toHaveAttribute(
    'href',
    'mailto:jane%3Fbcc%3Dx%25y@example.com?subject=Your%20order%20%237'
  )
})

it('says that emails could not be sent, and sends them again', async () => {
  vi.mocked(api.getAdminSummary).mockResolvedValue({ ...summary, failed_emails: 3 })
  vi.mocked(api.retryEmails).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce()
  renderApp(<AdminLayout />)
  expect(await screen.findByText(/^3 emails could not be sent/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByText('Could not send the emails again.')).toBeInTheDocument()

  vi.mocked(api.getAdminSummary).mockResolvedValue(summary)
  await waitFor(() => expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled())
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
  await waitFor(() => expect(screen.queryByText(/could not be sent/)).not.toBeInTheDocument())
  expect(api.retryEmails).toHaveBeenCalledTimes(2)
})
