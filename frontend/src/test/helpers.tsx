import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { AxiosError } from 'axios'
import type { AxiosResponse } from 'axios'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { AuthProvider } from '../contexts/AuthContext'
import { CartProvider } from '../contexts/CartContext'
import { ToastProvider } from '../contexts/ToastContext'
import { queryKeys } from '../services/queryKeys'
import type { Order, Page, Product, ShippingAddress, User } from '../types'

export const customer: User = {
  id: 1,
  email: 'jane@example.com',
  first_name: 'Jane',
  last_name: 'Doe',
  is_admin: false,
}

export const address: ShippingAddress = {
  full_name: 'Jane Doe',
  street: '1 Main Street',
  street2: '',
  city: 'New York',
  state: 'NY',
  zip_code: '10001',
  country: 'US',
  phone: '',
}

export function makeProduct(overrides: Partial<Product> = {}): Product {
  return {
    id: 1,
    name: 'Silk Dress',
    description: 'A silk dress',
    price: 120,
    category: 'dresses',
    images: ['/uploads/products/a.jpg'],
    stock: 1,
    is_available: true,
    ...overrides,
  }
}

export function makePage<T>(items: T[], total = items.length): Page<T> {
  return { items, total, page: 1, limit: 24 }
}

export function makeOrder(overrides: Partial<Order> = {}): Order {
  return {
    id: 7,
    subtotal: 120,
    shipping_amount: 0,
    tax_amount: 0,
    total_amount: 120,
    status: 'PENDING',
    payment_status: 'UNPAID',
    shipping_address: null,
    shipping_method: 'Standard shipping',
    items: [
      { id: 1, product_id: 1, quantity: 1, price: 120, product_name: 'Silk Dress', image: null },
    ],
    can_pay: true,
    can_cancel: true,
    pay_until: '2030-01-01T00:00:00Z',
    expires_at: '2030-01-01T00:05:00Z',
    paid_at: null,
    carrier: null,
    tracking_number: null,
    tracking_url: null,
    shipped_at: null,
    delivered_at: null,
    cancelled_at: null,
    created_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

/** The error of a request that the API said no to. */
export const refusal = (detail: unknown, status = 409) =>
  new AxiosError('x', '', undefined, null, { status, data: { detail } } as AxiosResponse)

export const fillCart = (...items: object[]) =>
  localStorage.setItem('seraphany_cart', JSON.stringify(items))

/** Renders inside the same providers as the real app, at the given address. */
export function renderApp(ui: ReactNode, { path = '/' } = {}) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  })
  queryClient.setQueryDefaults(queryKeys.admin.all, { staleTime: 0 })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <CartProvider>
            <ToastProvider>{ui}</ToastProvider>
          </CartProvider>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  )
}
