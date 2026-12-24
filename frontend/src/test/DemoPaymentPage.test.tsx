import { AxiosError } from 'axios'
import type { AxiosResponse } from 'axios'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useLocation } from 'react-router-dom'
import { beforeEach, expect, it, vi } from 'vitest'
import DemoPaymentPage from '../pages/DemoPaymentPage'
import * as api from '../services/api'
import { customer, makeOrder, renderApp } from './helpers'

vi.mock('../services/api')

const OrderPage = () => <p>Order page{useLocation().search}</p>

const renderPayment = () =>
  renderApp(
    <Routes>
      <Route path="/demo-payment/:sessionId" element={<DemoPaymentPage />} />
      <Route path="/orders/:id" element={<OrderPage />} />
    </Routes>,
    { path: '/demo-payment/demo-1' }
  )

beforeEach(() => {
  vi.mocked(api.getCurrentUser).mockResolvedValue(customer)
  vi.mocked(api.getDemoPayment).mockResolvedValue(makeOrder())
})

it('can be paid after a declined card', async () => {
  vi.mocked(api.finishDemoPayment)
    .mockRejectedValueOnce(
      new AxiosError('x', '', undefined, null, {
        status: 402,
        data: { detail: 'Your card was declined' },
      } as AxiosResponse)
    )
    .mockResolvedValue(makeOrder({ status: 'CONFIRMED' }))
  renderPayment()
  expect(await screen.findByText(/no money moves/)).toBeInTheDocument()
  expect(screen.getByText('$120.00')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Decline' }))
  expect(await screen.findByText('Your card was declined')).toHaveFocus()
  await userEvent.click(screen.getByRole('button', { name: 'Pay' }))
  expect(await screen.findByText('Order page?payment=done')).toBeInTheDocument()
  expect(vi.mocked(api.finishDemoPayment).mock.calls).toEqual([
    ['demo-1', 'decline'],
    ['demo-1', 'pay'],
  ])
})

it('offers nothing to pay once the order can’t be paid for', async () => {
  vi.mocked(api.getDemoPayment).mockResolvedValue(
    makeOrder({ status: 'CANCELLED', can_pay: false })
  )
  renderPayment()
  expect(await screen.findByText('This order was cancelled.')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Pay' })).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Back to order #7' })).toBeInTheDocument()
})
