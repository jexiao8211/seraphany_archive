import { useQuery } from '@tanstack/react-query'
import { getShopConfig } from '../services/api'
import { queryKeys } from '../services/queryKeys'

/** Whether payments are on, where the shop delivers, and the carriers it uses. */
export function useShopConfig() {
  return useQuery({ queryKey: queryKeys.config, queryFn: getShopConfig })
}
