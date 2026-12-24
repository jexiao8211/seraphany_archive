import type { InternalAxiosRequestConfig } from 'axios'
import { AxiosError } from 'axios'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Header from '../components/Header'
import ProtectedRoute from '../components/ProtectedRoute'
import LoginPage from '../pages/LoginPage'
import OrdersPage from '../pages/OrdersPage'
import { customer, renderApp } from './helpers'

/** Stands in for the network, so that the real API client and its 401 handling are tested. */
const network = vi.hoisted(() => ({ respond: vi.fn() }))
vi.mock('axios', async (importOriginal) => {
  const actual = await importOriginal<typeof import('axios')>()
  const create = () =>
    actual.default.create({
      adapter: async (config: InternalAxiosRequestConfig) => {
        const { status, data } = network.respond(config.url, config)
        const response = { status, data, statusText: '', headers: {}, config }
        if (status >= 400) throw new AxiosError('failed', '', config, null, response)
        return response
      },
    })
  return { ...actual, default: { ...actual.default, create } }
})

const app = (
  <>
    <Header />
    <Routes>
      <Route path="/" element={<p>Shop page</p>} />
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/orders" element={<OrdersPage />} />
      </Route>
    </Routes>
  </>
)

const order = {
  id: 7,
  user_id: 1,
  items: [],
  total_amount: 10,
  status: 'PENDING',
  shipping_address: null,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

async function logIn() {
  await userEvent.type(await screen.findByLabelText('Email'), 'jane@example.com')
  await userEvent.type(screen.getByLabelText('Password'), 'password123')
  await userEvent.click(screen.getByRole('button', { name: 'Login' }))
}

describe('sessions', () => {
  let orders: unknown[]

  beforeEach(() => {
    orders = [order]
    network.respond.mockImplementation((url: string) => {
      if (url === '/auth/login') return { status: 200, data: { access_token: 'good' } }
      if (url === '/auth/me') return { status: 200, data: customer }
      if (url === '/orders') return { status: 200, data: orders }
      throw new Error(`unexpected request to ${url}`)
    })
  })

  it('an expired login leaves you on a public page, just logged out', async () => {
    localStorage.setItem('auth_token', 'expired')
    network.respond.mockReturnValue({ status: 401, data: { detail: 'Expired' } })
    renderApp(app)
    await waitFor(() => expect(localStorage.getItem('auth_token')).toBeNull())
    expect(screen.getByText('Shop page')).toBeInTheDocument()
  })

  it('a server problem does not throw the login away', async () => {
    localStorage.setItem('auth_token', 'good')
    network.respond.mockReturnValue({ status: 503, data: {} })
    renderApp(app)
    await waitFor(() => expect(network.respond).toHaveBeenCalled())
    expect(localStorage.getItem('auth_token')).toBe('good')
  })

  it('a login that fails half way does not leave you logged in', async () => {
    network.respond.mockImplementation((url: string) =>
      url === '/auth/login'
        ? { status: 200, data: { access_token: 'good' } }
        : { status: 503, data: {} }
    )
    renderApp(app, { path: '/login' })
    await logIn()
    await waitFor(() => expect(network.respond).toHaveBeenCalledTimes(2))
    await waitFor(() => expect(localStorage.getItem('auth_token')).toBeNull())
  })

  it('sends a guest to log in, then back to the page they wanted', async () => {
    renderApp(app, { path: '/orders' })
    await logIn()
    expect(await screen.findByText('Order #7')).toBeInTheDocument()
  })

  it("does not show the previous person's orders to the next one", async () => {
    renderApp(app, { path: '/orders' })
    await logIn()
    await screen.findByText('Order #7')
    await userEvent.click(screen.getAllByRole('button', { name: 'Log out' })[0])

    orders = []
    await logIn()
    expect(await screen.findByText('No orders yet')).toBeInTheDocument()
    expect(screen.queryByText('Order #7')).not.toBeInTheDocument()
  })
})
