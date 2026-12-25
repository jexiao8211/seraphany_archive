import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { checkPayment } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { Order } from '../types'
import { useRefreshOrders } from './useRefreshOrders'

const CHECK_EVERY_MS = 2_000
const GIVE_UP_MS = 30_000

/**
 * The payment page sends the customer back with ?payment=done, sometimes before the shop has heard
 * that they paid. This asks until it has, and takes the mark out of the address, so that reloading
 * the page later doesn't thank them again.
 */
export function usePaymentCheck(order: Order | undefined) {
  const queryClient = useQueryClient()
  const refreshOrders = useRefreshOrders()
  const [searchParams, setSearchParams] = useSearchParams()
  const [hasReturned, setHasReturned] = useState(false)

  const id = order?.id ?? 0
  const status = order?.status
  const isReturning = searchParams.get('payment') === 'done'
  const isChecking = isReturning && status === 'PENDING'

  const check = useQuery({
    queryKey: [...queryKeys.orders.detail(id), 'payment'],
    queryFn: async () => {
      const latest = await checkPayment(id)
      queryClient.setQueryData(queryKeys.orders.detail(id), latest)
      return latest.status
    },
    enabled: isChecking,
    refetchInterval: CHECK_EVERY_MS,
    retry: false,
    gcTime: 0,
  })

  useEffect(() => {
    if (!isReturning || !status) return
    const finish = () => {
      setHasReturned(true)
      setSearchParams(
        (params) => {
          params.delete('payment')
          return params
        },
        { replace: true }
      )
      refreshOrders()
    }
    const timer = setTimeout(finish, isChecking ? GIVE_UP_MS : 0)
    return () => clearTimeout(timer)
  }, [isReturning, isChecking, status, setSearchParams, refreshOrders])

  return {
    isChecking,
    isThanks: hasReturned && status === 'CONFIRMED',
    /** The time is up and the shop still hasn't heard. */
    isLate: hasReturned && status === 'PENDING',
    checkAgain: check.refetch,
    isCheckingAgain: check.isFetching,
    error: check.error,
  }
}
