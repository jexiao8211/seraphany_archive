import type { InternalAxiosRequestConfig } from 'axios'
import { AxiosError } from 'axios'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Link, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import Header from '../components/Header'
import ProtectedRoute from '../components/ProtectedRoute'
import { useAuth } from '../contexts/AuthContext'
import LoginPage from '../pages/LoginPage'
import OrdersPage from '../pages/OrdersPage'
import { customer, makeOrder, makePage, renderApp } from './helpers'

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

function LogOut() {
  const { logout } = useAuth()
  return <button onClick={() => logout().catch(() => {})}>Log out</button>
}

const app = (
  <>
    <Header />
    <LogOut />
    <Link to="/orders">Open orders</Link>
    <Routes>
      <Route path="/" element={<p>Shop page</p>} />
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/orders" element={<OrdersPage />} />
      </Route>
    </Routes>
  </>
)

const ok = (data: unknown) => ({ status: 200, data })

async function logIn() {
  await userEvent.type(await screen.findByLabelText('Email'), 'jane@example.com')
  await userEvent.type(screen.getByLabelText('Password'), 'password123')
  await userEvent.click(screen.getByRole('button', { name: /^log ?in$/i }))
}

const findAccountLink = () => screen.findAllByRole('link', { name: 'Your account' })
const findLoginLink = () => screen.findAllByRole('link', { name: 'Log in' })

describe('sessions', () => {
  /** What the server would say. Its cookie can't be seen from here. */
  let isLoggedIn: boolean
  let orders: ReturnType<typeof makePage>
  /** Set to make the server answer some address in another way. */
  let failures: Record<string, number>

  beforeEach(() => {
    isLoggedIn = false
    orders = makePage([makeOrder()])
    failures = {}
    network.respond.mockImplementation((url: string) => {
      if (failures[url]) return { status: failures[url], data: {} }
      if (url === '/auth/login') {
        isLoggedIn = true
        return ok(customer)
      }
      if (url === '/auth/logout') {
        isLoggedIn = false
        return ok(null)
      }
      if (!isLoggedIn) return { status: 401, data: { detail: 'Please log in' } }
      if (url === '/auth/me') return ok(customer)
      if (url === '/orders') return ok(orders)
      throw new Error(`unexpected request to ${url}`)
    })
  })

  afterEach(() => vi.unstubAllGlobals())

  it('knows a returning visitor, and keeps nothing about the login in the page’s storage', async () => {
    isLoggedIn = true
    renderApp(app)
    await findAccountLink()
    expect(Object.keys(localStorage)).toEqual(['seraphany_cart'])
  })

  it('an expired login leaves you on a public page, just logged out', async () => {
    renderApp(app)
    await findLoginLink()
    expect(screen.getByText('Shop page')).toBeInTheDocument()
  })

  it('a login that ends while you look around asks you to log in again', async () => {
    isLoggedIn = true
    renderApp(app)
    await findAccountLink()
    isLoggedIn = false
    await userEvent.click(screen.getByText('Open orders'))
    await logIn()
    expect(await screen.findByText('Order #7')).toBeInTheDocument()
  })

  it('a server problem does not throw the login away', async () => {
    isLoggedIn = true
    failures = { '/orders': 503 }
    renderApp(app, { path: '/orders' })
    expect(await screen.findByText('Could not load your orders')).toBeInTheDocument()
    await findAccountLink()
    expect(network.respond).not.toHaveBeenCalledWith('/auth/logout', expect.anything())
  })

  it('a login that fails does not leave you logged in', async () => {
    failures = { '/auth/login': 503 }
    renderApp(app, { path: '/login' })
    await logIn()
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    await findLoginLink()
  })

  it('a logout that did not reach the server does not pretend that it did', async () => {
    isLoggedIn = true
    failures = { '/auth/logout': 503 }
    renderApp(app)
    await findAccountLink()
    await userEvent.click(screen.getByText('Log out'))
    await waitFor(() =>
      expect(network.respond).toHaveBeenCalledWith('/auth/logout', expect.anything())
    )
    await findAccountLink()
  })

  it('opens in a browser that lets no tab talk to another', async () => {
    vi.stubGlobal(
      'BroadcastChannel',
      class {
        constructor() {
          throw new DOMException('blocked', 'SecurityError')
        }
      }
    )
    renderApp(app, { path: '/login' })
    await logIn()
    await findAccountLink()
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
    await userEvent.click(screen.getByText('Log out'))

    orders = makePage([])
    await logIn()
    expect(await screen.findByText('No orders yet')).toBeInTheDocument()
    expect(screen.queryByText('Order #7')).not.toBeInTheDocument()
  })

  describe('with a second tab open', () => {
    let otherTab: BroadcastChannel
    const heard = vi.fn()
    const reload = vi.fn()

    beforeEach(() => {
      otherTab = new BroadcastChannel('seraphany_login')
      otherTab.onmessage = ({ data }) => heard(data)
      vi.stubGlobal('location', { ...window.location, reload })
    })
    afterEach(() => otherTab.close())

    it('starts again when someone else logs in there', async () => {
      isLoggedIn = true
      renderApp(app)
      await findAccountLink()
      otherTab.postMessage(customer.id)
      await new Promise((resolve) => setTimeout(resolve, 50))
      expect(reload).not.toHaveBeenCalled()

      otherTab.postMessage(customer.id + 1)
      await waitFor(() => expect(reload).toHaveBeenCalledTimes(1))
    })

    it('tells it about logging in and out', async () => {
      renderApp(app, { path: '/login' })
      await logIn()
      await waitFor(() => expect(heard.mock.calls).toEqual([[customer.id]]))
      await userEvent.click(screen.getByText('Log out'))
      await waitFor(() => expect(heard.mock.calls).toEqual([[customer.id], [null]]))
      expect(reload).not.toHaveBeenCalled()
    })
  })
})
