import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import CartPage from '../pages/CartPage'
import * as api from '../services/api'
import type { QuoteRequest } from '../types'
import { customer, makeOrder, makePage, renderApp } from './helpers'

vi.mock('../services/api')

const dress = { id: 1, name: 'Silk Dress', price: 120, quantity: 1, image: '/a_full.webp' }

const fillCart = (...items: object[]) =>
  localStorage.setItem('seraphany_cart', JSON.stringify(items))

/** The API's answer for a shop where every product costs `price` and `available` are left. */
const answerQuotes = ({ price = 120, available = 5, name = 'Silk Dress' as string | null } = {}) =>
  vi.mocked(api.getQuote).mockImplementation(async ({ items }: QuoteRequest) => ({
    lines: items.map(({ product_id, quantity }) => ({
      product_id,
      quantity,
      name,
      price,
      available,
      image: null,
      line_total: price * quantity,
    })),
    subtotal: 0,
    shipping_options: [],
    shipping_rate_id: null,
    shipping_amount: null,
    tax_amount: null,
    total: 0,
  }))

const checkoutLink = () => screen.queryByRole('link', { name: 'Check out' })

beforeEach(() => {
  vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('guest'))
  answerQuotes()
})

it('shows the small photo, and today’s price next to the one it was added at', async () => {
  answerQuotes({ price: 150 })
  fillCart({ ...dress, quantity: 2 })
  renderApp(<CartPage />)
  expect(await screen.findByText('$150.00 (was $120.00)')).toBeInTheDocument()
  expect(screen.getAllByText('$300.00').length).toBeGreaterThan(0)
  expect(screen.getByAltText('Silk Dress')).toHaveAttribute('src', '/a_thumb.webp')
  expect(checkoutLink()).toBeInTheDocument()
})

it('offers what is left when the cart asks for too many', async () => {
  answerQuotes({ available: 2 })
  fillCart({ ...dress, quantity: 3 })
  renderApp(<CartPage />)
  await userEvent.click(await screen.findByRole('button', { name: 'Change to 2' }))

  expect(within(screen.getByRole('group')).getByText('2')).toBeInTheDocument()
  expect(screen.queryByText('Only 2 left')).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'One more Silk Dress' })).toBeDisabled()
  expect(checkoutLink()).toBeInTheDocument()
})

it.each([
  ['Sold out', { available: 0 }],
  ['No longer for sale', { available: 0, name: null }],
])('blocks checkout until an item is removed: %s', async (problem, quote) => {
  answerQuotes(quote)
  fillCart(dress)
  renderApp(<CartPage />)
  expect(await screen.findByText(problem)).toBeInTheDocument()
  expect(checkoutLink()).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Check out' })).toBeDisabled()

  await userEvent.click(screen.getByRole('button', { name: 'Remove Silk Dress' }))
  expect(screen.getByText('Your cart is empty')).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Your cart' })).toHaveFocus()
})

it('says when it is the customer’s own unpaid order that holds the item', async () => {
  answerQuotes({ available: 0 })
  vi.mocked(api.getCurrentUser).mockResolvedValue(customer)
  vi.mocked(api.getOrders).mockResolvedValue(makePage([makeOrder()]))
  fillCart(dress)
  renderApp(<CartPage />)
  const link = await screen.findByRole('link', { name: 'Held for you in order #7' })
  expect(link).toHaveAttribute('href', '/orders/7')
})

it('still works when prices can’t be checked', async () => {
  vi.mocked(api.getQuote).mockRejectedValue(new Error('offline'))
  fillCart(dress)
  renderApp(<CartPage />)
  expect(await screen.findByText(/could not check the latest prices/)).toBeInTheDocument()
  expect(checkoutLink()).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'One more Silk Dress' }))
  await waitFor(() => expect(screen.getAllByText('$240.00').length).toBeGreaterThan(0))
})
