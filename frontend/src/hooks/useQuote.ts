import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useCart } from '../contexts/CartContext'
import { getQuote } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { QuoteRequest } from '../types'

/**
 * What the cart costs right now, according to the API. Add a country for shipping and tax.
 *
 * While a changed cart is being priced, `data` still holds the old price and `isPlaceholderData`
 * is true: don't let anyone order at that moment.
 */
export function useQuote(delivery: Omit<QuoteRequest, 'items'> = {}) {
  const { items } = useCart()
  const request = {
    items: items.map((item) => ({ product_id: item.id, quantity: item.quantity })),
    ...delivery,
  }
  return useQuery({
    queryKey: queryKeys.products.quote(request),
    queryFn: () => getQuote(request),
    enabled: items.length > 0,
    placeholderData: keepPreviousData,
    staleTime: 0, // stock and prices can change at any moment
  })
}
