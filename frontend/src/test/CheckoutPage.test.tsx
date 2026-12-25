import { AxiosError } from 'axios'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Link, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuth } from '../contexts/AuthContext'
import { useCart } from '../contexts/CartContext'
import CheckoutPage from '../pages/CheckoutPage'
import * as api from '../services/api'
import type { Quote, QuoteRequest } from '../types'
import { address, customer, fillCart, makeOrder, makePage, refusal, renderApp } from './helpers'

vi.mock('../services/api')

const standard = { id: 1, name: 'Standard', price: 0, min_days: 5, max_days: 8 }
const express = { id: 2, name: 'Express', price: 25, min_days: null, max_days: 2 }

let price: number

/** Tax is $10 in California, express costs $25, and nothing goes to France. */
const quoteFor = ({ items, country, state, shipping_rate_id }: QuoteRequest): Quote => {
  const subtotal = price * items[0].quantity
  const isServed = !!country && country !== 'FR'
  const chosen = shipping_rate_id === 2 ? express : standard
  const tax = state === 'CA' ? 10 : 0
  return {
    lines: [
      {
        product_id: 1,
        name: 'Silk Dress',
        price,
        image: null,
        quantity: items[0].quantity,
        available: 5,
      },
    ],
    subtotal,
    shipping_options: isServed ? [standard, express] : [],
    shipping_rate_id: isServed ? chosen.id : null,
    shipping_amount: isServed ? chosen.price : null,
    tax_amount: isServed ? tax : null,
    total: isServed ? subtotal + chosen.price + tax : subtotal,
  }
}

const goTo = vi.fn()
const payButton = (amount: string) => screen.findByRole('button', { name: `Pay ${amount}` })
const sentOrders = () => vi.mocked(api.createOrder).mock.calls.map(([order]) => order)

/** Anywhere else in the shop, with what can happen there. */
function Elsewhere() {
  const { login } = useAuth()
  const { addItem } = useCart()
  return (
    <>
      <p>Order page</p>
      <button onClick={() => login('', '')}>Log in as someone else</button>
      <button onClick={() => addItem({ id: 1, name: 'Silk Dress', price: 120 })}>Add</button>
      <Link to="/checkout">Check out</Link>
    </>
  )
}

const renderCheckout = () =>
  renderApp(
    <Routes>
      <Route path="/checkout" element={<CheckoutPage />} />
      <Route path="*" element={<Elsewhere />} />
    </Routes>,
    { path: '/checkout' }
  )

beforeEach(() => {
  price = 120
  fillCart({ id: 1, name: 'Silk Dress', price: 120, quantity: 1 })
  vi.stubGlobal('location', { ...window.location, assign: goTo })
  vi.mocked(api.getCurrentUser).mockResolvedValue(customer)
  vi.mocked(api.getShopConfig).mockResolvedValue({
    payments: 'stripe',
    countries: ['CA', 'FR', 'US'],
    carriers: [],
  })
  vi.mocked(api.getOrders).mockResolvedValue(makePage([makeOrder({ shipping_address: address })]))
  vi.mocked(api.getQuote).mockImplementation(async (request) => quoteFor(request))
  vi.mocked(api.createOrder).mockReset().mockResolvedValue(makeOrder())
  vi.mocked(api.startPayment).mockReset().mockResolvedValue('https://pay.example/7')
})

afterEach(() => vi.unstubAllGlobals())

it('orders to the last address used, empties the cart and opens the payment page', async () => {
  renderCheckout()
  await userEvent.click(await payButton('$120.00'))
  await waitFor(() => expect(goTo).toHaveBeenCalledWith('https://pay.example/7'))
  expect(sentOrders()).toEqual([
    {
      items: [{ product_id: 1, quantity: 1 }],
      shipping_address: address,
      shipping_rate_id: 1,
      expected_total: 120,
      checkout_key: expect.any(String),
    },
  ])
  expect(localStorage.getItem('seraphany_cart')).toBe('[]')
  expect(await screen.findByText('Order page')).toBeInTheDocument() // where Back leads to
})

it('leads to the order when the payment page can’t be opened', async () => {
  vi.mocked(api.startPayment).mockRejectedValue(new Error('offline'))
  renderCheckout()
  await userEvent.click(await payButton('$120.00'))
  expect(await screen.findByText('Order page')).toBeInTheDocument()
  expect(goTo).not.toHaveBeenCalled()
})

it('can’t be ordered while the total is being worked out again', async () => {
  renderCheckout()
  await payButton('$120.00')
  await userEvent.selectOptions(screen.getByLabelText('State'), 'CA')
  expect(screen.getByRole('button', { name: 'Updating the total…' })).toBeDisabled()
  await payButton('$130.00')
  await userEvent.click(screen.getByLabelText(/Express/))
  await userEvent.click(await payButton('$155.00'))
  await waitFor(() => expect(sentOrders()).toHaveLength(1))
  expect(sentOrders()[0]).toMatchObject({ shipping_rate_id: 2, expected_total: 155 })
})

it('explains what is missing and goes to the first of it', async () => {
  vi.mocked(api.getOrders).mockResolvedValue(makePage([]))
  renderCheckout()
  await userEvent.click(await payButton('$120.00'))
  expect(screen.getByText('Enter a city')).toBeInTheDocument()
  expect(screen.getByLabelText('Street and number')).toHaveFocus()
  expect(sentOrders()).toEqual([])
})

it('says so when the shop does not deliver somewhere', async () => {
  renderCheckout()
  await payButton('$120.00')
  await userEvent.selectOptions(screen.getByLabelText('Country'), 'France')
  expect(await screen.findByText('Sorry, we don’t deliver to France.')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Pay' })).toBeDisabled()
})

it('shows the new total when prices changed, and orders at that one as a new request', async () => {
  renderCheckout()
  const button = await payButton('$120.00')
  price = 150
  vi.mocked(api.createOrder).mockRejectedValueOnce(refusal('Prices have changed.'))
  await userEvent.click(button)
  expect(await screen.findByText('Prices have changed.')).toHaveFocus()

  await userEvent.click(await payButton('$150.00'))
  await waitFor(() => expect(sentOrders()).toHaveLength(2))
  const [first, second] = sentOrders()
  expect(second.expected_total).toBe(150)
  expect(second.checkout_key).not.toBe(first.checkout_key)
})

it('repeats the very same request when no answer came, so it can’t order twice', async () => {
  vi.mocked(api.createOrder).mockRejectedValueOnce(new AxiosError('Network Error'))
  renderCheckout()
  await userEvent.click(await payButton('$120.00'))
  await screen.findByRole('alert')
  // A new quote would say "sold out" if the order did get through and holds the item.
  expect(api.getQuote).toHaveBeenCalledTimes(1)

  await userEvent.click(await payButton('$120.00'))
  await waitFor(() => expect(sentOrders()).toHaveLength(2))
  expect(sentOrders()[1]).toEqual(sentOrders()[0])
})

it('keeps the cart when the shop is not taking payments', async () => {
  vi.mocked(api.getShopConfig).mockResolvedValue({
    payments: 'off',
    countries: ['US'],
    carriers: [],
  })
  renderCheckout()
  expect(await screen.findByText('We are not taking orders right now')).toBeInTheDocument()
  expect(JSON.parse(localStorage.getItem('seraphany_cart')!)).toHaveLength(1)
})

describe('an address that was typed but not used yet', () => {
  const street = () => screen.findByLabelText('Street and number')
  const typeStreet = async () => {
    await userEvent.clear(await street())
    await userEvent.type(await street(), '5 New Road')
  }

  it('is still there after a visit to the cart', async () => {
    renderCheckout()
    await typeStreet()
    await userEvent.click(screen.getByRole('link', { name: 'Back to cart' }))
    await userEvent.click(await screen.findByRole('link', { name: 'Check out' }))
    expect(await street()).toHaveValue('5 New Road')
  })

  it('is not shown to the next person', async () => {
    vi.mocked(api.login).mockResolvedValue({ ...customer, id: 2 })
    renderCheckout()
    await typeStreet()
    await userEvent.click(screen.getByRole('link', { name: 'Back to cart' }))
    await userEvent.click(await screen.findByText('Log in as someone else'))
    await userEvent.click(screen.getByRole('link', { name: 'Check out' }))
    expect(await street()).toHaveValue('1 Main Street')
  })

  it('is forgotten once it was ordered to', async () => {
    renderCheckout()
    await typeStreet()
    await userEvent.click(await payButton('$120.00'))
    await userEvent.click(await screen.findByText('Add'))
    await userEvent.click(screen.getByRole('link', { name: 'Check out' }))
    expect(await street()).toHaveValue('1 Main Street')
  })
})
