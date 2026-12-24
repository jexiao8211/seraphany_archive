import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { getAdminOrder } from '../../services/api'
import { queryKeys } from '../../services/queryKeys'

/** Loads the order whose id is in the page's address, with what only an admin may see. */
export function useAdminOrder() {
  const id = Number(useParams().id)
  return useQuery({
    queryKey: queryKeys.admin.order(id),
    queryFn: () => getAdminOrder(id),
    enabled: id > 0,
    staleTime: 0, // the customer may pay or cancel at any moment
  })
}
