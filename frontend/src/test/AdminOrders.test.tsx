import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { Route, Routes } from 'react-router-dom'
import { beforeEach, expect, it, vi } from 'vitest'
import OrderPage from '../pages/admin/OrderPage'
import OrdersPage from '../pages/admin/OrdersPage'
import PackingSlipPage from '../pages/admin/PackingSlipPage'
import * as api from '../services/api'
import type { AdminOrder } from '../types'
import { makeOrder, makePage, renderApp } from './helpers'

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

const refusal = (detail: string) => {
  const config = { headers: new AxiosHeaders() }
  const response = { status: 409, statusText: '', data: { detail }, headers: {}, config }
  return new AxiosError('', '', config, null, response)
}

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
  vi.mocked(api.getAdminSummary).mockResolvedValue({
    orders_to_ship: 1,
    refunds_to_fix: 0,
    new_messages: 0,
  })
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
  const address = {
    full_name: 'Jane Doe',
    street: '1 Main St',
    street2: '',
    city: 'Portland',
    state: 'OR',
    zip_code: '97201',
    country: 'US',
    phone: '',
  }
  renderOrder(makeAdminOrder({ shipping_address: address }), <PackingSlipPage />)
  expect(await screen.findByText('Silk Dress')).toBeInTheDocument()
  expect(screen.getByText('Portland, OR 97201')).toBeInTheDocument()
  expect(screen.queryByText(/\$/)).not.toBeInTheDocument()
})
