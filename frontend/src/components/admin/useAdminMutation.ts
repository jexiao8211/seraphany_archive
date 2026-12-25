import { useQueryClient } from '@tanstack/react-query'
import type { QueryKey } from '@tanstack/react-query'
import { useSingleMutation } from '../../hooks/useSingleMutation'
import { queryKeys } from '../../services/queryKeys'

interface Options<Result, Input> {
  mutationFn: (input: Input) => Promise<Result>
  /** What changes besides the admin pages. */
  changes?: QueryKey[]
  onSuccess?: (result: Result, input: Input) => void
  onError?: (error: Error) => void
}

/**
 * A change made on an admin page. It stays pending until the page shows the new state, so a button
 * can't be used twice. A refused change also refreshes: the page was usually out of date.
 */
export function useAdminMutation<Result, Input>({
  changes = [],
  ...options
}: Options<Result, Input>) {
  const queryClient = useQueryClient()
  return useSingleMutation({
    ...options,
    onSettled: () =>
      Promise.all(
        [queryKeys.admin.all, ...changes].map((queryKey) =>
          queryClient.invalidateQueries({ queryKey })
        )
      ),
  })
}
