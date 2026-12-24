import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { getOrder } from '../services/api'
import { queryKeys } from '../services/queryKeys'

/** Loads the order whose id is in the page's address. */
export function useOrder() {
  const id = Number(useParams().id)
  return useQuery({
    queryKey: queryKeys.orders.detail(id),
    queryFn: () => getOrder(id),
    enabled: id > 0,
  })
}
