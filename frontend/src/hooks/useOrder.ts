import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { getOrder, getOrders } from '../services/api'
import { queryKeys } from '../services/queryKeys'

const REFRESH_MS = 60_000
// The shop sends, cancels and refunds orders on its own, so an earlier answer may be out of date.
const staleTime = 0

/** Loads the order whose id is in the page's address. */
export function useOrder() {
  const id = Number(useParams().id)
  return useQuery({
    queryKey: queryKeys.orders.detail(id),
    queryFn: () => getOrder(id),
    enabled: id > 0,
    staleTime,
    // An unpaid order cancels itself when its time is up.
    refetchInterval: ({ state }) =>
      state.data?.status === 'PENDING' && state.data.expires_at ? REFRESH_MS : false,
  })
}

/** One page of the customer's orders, newest first. */
export function useOrders(page = 1, { enabled = true } = {}) {
  return useQuery({
    queryKey: queryKeys.orders.list(page),
    queryFn: () => getOrders({ page }),
    enabled,
    staleTime,
    placeholderData: keepPreviousData,
  })
}
