import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { AuthProvider } from '../contexts/AuthContext'
import { CartProvider } from '../contexts/CartContext'
import { ToastProvider } from '../contexts/ToastContext'
import type { Order, Page, Product, User } from '../types'

export const customer: User = {
  id: 1,
  email: 'jane@example.com',
  first_name: 'Jane',
  last_name: 'Doe',
  is_admin: false,
  created_at: '2026-01-01T00:00:00Z',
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
    user_id: 1,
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
    expires_at: '2030-01-01T00:00:00Z',
    paid_at: null,
    carrier: null,
    tracking_number: null,
    tracking_url: null,
    shipped_at: null,
    delivered_at: null,
    cancelled_at: null,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

/** Renders inside the same providers as the real app, at the given address. */
export function renderApp(ui: ReactNode, { path = '/' } = {}) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  })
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
