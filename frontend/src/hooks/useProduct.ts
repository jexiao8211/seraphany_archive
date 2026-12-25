import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { getProduct } from '../services/api'
import { queryKeys } from '../services/queryKeys'

/** Loads the product whose id is in the page's address. */
export function useProduct() {
  const id = Number(useParams().id)
  return useQuery({
    queryKey: queryKeys.products.detail(id),
    queryFn: () => getProduct(id),
    enabled: id > 0,
  })
}
