import { act, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import OrderDetailsPage from '../pages/OrderDetailsPage'
import * as api from '../services/api'
import type { Order, Quote } from '../types'
import { formatTime } from '../utils/format'
import { customer, fillCart, makeOrder, renderApp } from './helpers'

vi.mock('../services/api')

const paid = makeOrder({
  status: 'CONFIRMED',
  payment_status: 'PAID',
  can_pay: false,
  paid_at: '2026-01-02T00:00:00Z',
})
const cancelled = makeOrder({ status: 'CANCELLED', can_pay: false, can_cancel: false })

const Address = () => <p>at {useLocation().pathname + useLocation().search}</p>

const renderOrder = (order: Order, search = '') => {
  vi.mocked(api.getOrder).mockResolvedValue(order)
  return renderApp(
    <>
      <Address />
      <Routes>
        <Route path="/orders/:id" element={<OrderDetailsPage />} />
        <Route path="/cart" element={null} />
      </Routes>
    </>,
    { path: `/orders/7${search}` }
  )
}

beforeEach(() => {
  vi.mocked(api.getCurrentUser).mockResolvedValue(customer)
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('what the customer is told', () => {
  it.each<[string, Partial<Order>, RegExp, RegExp]>([
    ['unpaid', {}, /^Unpaid$/, /items are held until/],
    [
      'out of time',
      { can_pay: false, expires_at: '2020-01-01T00:00:00Z' },
      /^Unpaid$/,
      /time to pay has run out/,
    ],
    [
      'an order from the first version',
      { can_pay: false, pay_until: null, expires_at: null, shipping_method: null },
      /^Unpaid$/,
      /in touch about payment/,
    ],
    ['paid', paid, /^Paid$/, /getting your order ready/],
    ['cancelled', cancelled, /^Cancelled$/, /not charged/],
    [
      'refund pending',
      { ...cancelled, payment_status: 'REFUND_PENDING' },
      /^Refund pending$/,
      /are refunding/,
    ],
    [
      'refund failed',
      { ...cancelled, payment_status: 'REFUND_FAILED' },
      /^Refund delayed$/,
      /longer than usual/,
    ],
  ])('%s', async (_, order, badge, sentence) => {
    renderOrder(makeOrder(order))
    expect(await screen.findByText(sentence)).toBeInTheDocument()
    expect(screen.getAllByText(badge).some((element) => element.classList.contains('badge'))).toBe(
      true
    )
    const canPay = order.can_pay ?? true
    expect(screen.queryAllByRole('button', { name: /Pay now/ })).toHaveLength(canPay ? 1 : 0)
  })

  it('names the time to pay by, which is before the order is cancelled', async () => {
    const order = makeOrder()
    renderOrder(order)
    expect(
      await screen.findByText(`Your items are held until ${formatTime(order.pay_until!)}.`)
    ).toBeInTheDocument()
  })

  it('links to the carrier’s page in a new tab', async () => {
    renderOrder({
      ...paid,
      status: 'SHIPPED',
      carrier: 'USPS',
      tracking_number: '94',
      tracking_url: 'https://track.example/94',
    })
    const link = await screen.findByRole('link', { name: /USPS 94/ })
    expect(link).toHaveAttribute('href', 'https://track.example/94')
    expect(link).toHaveAttribute('rel', 'noreferrer')
  })
})

describe('coming back from the payment page', () => {
  it('thanks once and cleans the address', async () => {
    renderOrder(paid, '?payment=done')
    expect(await screen.findByText('Thank you!')).toBeInTheDocument()
    expect(await screen.findByText('at /orders/7')).toBeInTheDocument()
    expect(api.checkPayment).not.toHaveBeenCalled()
  })

  it('does not thank for an order that was opened later', async () => {
    renderOrder(paid)
    await screen.findByText(/getting your order ready/)
    expect(screen.queryByText('Thank you!')).not.toBeInTheDocument()
  })

  it('keeps asking until the shop has heard of the payment', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(api.checkPayment)
      .mockResolvedValueOnce(makeOrder())
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue(paid)
    renderOrder(makeOrder(), '?payment=done')
    expect(await screen.findByText('Checking your payment…')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Pay now/ })).not.toBeInTheDocument()

    vi.mocked(api.getOrder).mockResolvedValue(paid)
    await act(() => vi.advanceTimersByTimeAsync(5_000))
    expect(await screen.findByText('Thank you!')).toBeInTheDocument()
    expect(api.checkPayment).toHaveBeenCalledTimes(3)
  })

  it('stops asking after a while and offers to check again', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(api.checkPayment).mockResolvedValue(makeOrder())
    renderOrder(makeOrder(), '?payment=done')
    await screen.findByText('Checking your payment…')
    await act(() => vi.advanceTimersByTimeAsync(31_000))
    expect(screen.getByText(/have not heard about your payment/)).toBeInTheDocument()
    const asked = vi.mocked(api.checkPayment).mock.calls.length
    await act(() => vi.advanceTimersByTimeAsync(10_000))
    expect(api.checkPayment).toHaveBeenCalledTimes(asked)

    vi.mocked(api.checkPayment).mockResolvedValue(paid)
    vi.useRealTimers()
    await userEvent.click(screen.getByRole('button', { name: 'Check again' }))
    expect(await screen.findByText('Thank you!')).toBeInTheDocument()
  })
})

it('can be paid again after Back shows the page exactly as it was left', async () => {
  const goTo = vi.fn()
  vi.stubGlobal('location', { ...window.location, assign: goTo })
  vi.mocked(api.startPayment).mockResolvedValue('https://pay.example/7')
  renderOrder(makeOrder())
  await userEvent.click(await screen.findByRole('button', { name: /Pay now/ }))
  await waitFor(() => expect(goTo).toHaveBeenCalledWith('https://pay.example/7'))
  expect(await screen.findByRole('button', { name: /One moment/ })).toBeDisabled()

  const back = Object.assign(new Event('pageshow'), { persisted: true })
  act(() => void window.dispatchEvent(back))
  expect(await screen.findByRole('button', { name: /Pay now/ })).toBeEnabled()
})

it('cancels only after a yes, and names the refund', async () => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
  vi.mocked(api.cancelOrder).mockResolvedValue(cancelled)
  renderOrder(paid)
  const button = await screen.findByRole('button', { name: 'Cancel this order' })
  await userEvent.click(button)
  expect(confirm).toHaveBeenCalledWith('Cancel this order? We will refund $120.00.')
  expect(api.cancelOrder).not.toHaveBeenCalled()

  confirm.mockReturnValue(true)
  await userEvent.click(button)
  expect(vi.mocked(api.cancelOrder).mock.calls[0][0]).toBe(7)
  confirm.mockRestore()
})

it('buys again what is still for sale and names the rest', async () => {
  const [dress] = cancelled.items
  const bag = { ...dress, id: 2, product_id: 2, product_name: 'Leather Bag' }
  const line = { price: 130, image: null, quantity: 1 }
  vi.mocked(api.getQuote).mockResolvedValue({
    lines: [
      { ...line, product_id: 1, name: 'Silk Dress', available: 1 },
      { ...line, product_id: 2, name: 'Leather Bag', available: 0 },
    ],
  } as Quote)
  renderOrder({ ...cancelled, items: [dress, bag] })
  await userEvent.click(await screen.findByRole('button', { name: 'Buy again' }))
  expect(await screen.findByText(/No longer for sale: Leather Bag/)).toBeInTheDocument()
  expect(JSON.parse(localStorage.getItem('seraphany_cart')!)).toEqual([
    { id: 1, name: 'Silk Dress', price: 130, quantity: 1 },
  ])
})

it.each([
  ['fewer', 1, 3],
  ['more', 4, 4],
])('buying again with %s in the cart keeps the larger number', async (_, inCart, result) => {
  const [dress] = cancelled.items
  const line = { product_id: 1, name: 'Silk Dress', price: 120, image: null }
  vi.mocked(api.getQuote).mockResolvedValue({
    lines: [{ ...line, quantity: 5, available: 3 }],
  } as Quote)
  fillCart({ id: 1, name: 'Silk Dress', price: 120, quantity: inCart })
  renderOrder({ ...cancelled, items: [{ ...dress, quantity: 5 }] })
  await userEvent.click(await screen.findByRole('button', { name: 'Buy again' }))
  expect(await screen.findByText('at /cart')).toBeInTheDocument()
  expect(JSON.parse(localStorage.getItem('seraphany_cart')!)[0].quantity).toBe(result)
})
