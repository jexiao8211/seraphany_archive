import type { AdminOrderFilters, AdminProductFilters, ProductFilters, QuoteRequest } from '../types'

/**
 * React Query cache keys. Invalidating an `all` key refreshes every list and detail page under it,
 * so nothing is left showing old data after a change.
 */
export const queryKeys = {
  config: ['config'] as const,
  products: {
    all: ['products'] as const,
    list: (filters: ProductFilters = {}) => ['products', 'list', filters] as const,
    detail: (id: number) => ['products', 'detail', id] as const,
    categories: ['products', 'categories'] as const,
    /** Under products, because a quote depends on their prices and stock. */
    quote: (request: QuoteRequest) => ['products', 'quote', request] as const,
  },
  orders: {
    all: ['orders'] as const,
    list: (page: number) => ['orders', 'list', page] as const,
    detail: (id: number) => ['orders', 'detail', id] as const,
    demoPayment: (sessionId: string) => ['orders', 'demo-payment', sessionId] as const,
  },
  admin: {
    all: ['admin'] as const,
    summary: ['admin', 'summary'] as const,
    products: (filters: AdminProductFilters) => ['admin', 'products', filters] as const,
    orders: (filters: AdminOrderFilters) => ['admin', 'orders', 'list', filters] as const,
    order: (id: number) => ['admin', 'orders', 'detail', id] as const,
    users: (filters: object) => ['admin', 'users', filters] as const,
    messages: (filters: object) => ['admin', 'messages', filters] as const,
    countries: ['admin', 'countries'] as const,
    shippingRates: ['admin', 'shipping-rates'] as const,
    taxRates: ['admin', 'tax-rates'] as const,
  },
}
