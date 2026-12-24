import type { ProductFilters } from './api'

/**
 * React Query cache keys. Invalidating `products.all` or `orders.all` refreshes every list and
 * detail page under it, so nothing is left showing old data after a change.
 */
export const queryKeys = {
  products: {
    all: ['products'] as const,
    list: (filters: ProductFilters = {}) => ['products', 'list', filters] as const,
    detail: (id: number) => ['products', 'detail', id] as const,
  },
  orders: {
    all: ['orders'] as const,
    list: () => ['orders', 'list'] as const,
    detail: (id: number) => ['orders', 'detail', id] as const,
  },
}
