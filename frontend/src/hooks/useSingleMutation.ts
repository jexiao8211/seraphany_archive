import { useMutation } from '@tanstack/react-query'
import type { UseMutationOptions } from '@tanstack/react-query'
import { useRef } from 'react'

/**
 * useMutation that ignores a second start while the first is still running. `isPending` disables a
 * button a moment too late to stop the second half of a double click.
 */
export function useSingleMutation<Result, Input = void>(
  options: UseMutationOptions<Result, Error, Input>
) {
  const mutation = useMutation(options)
  const isRunning = useRef(false)

  const mutate = (input: Input) => {
    if (isRunning.current) return
    isRunning.current = true
    mutation.mutateAsync(input).then(
      () => (isRunning.current = false),
      () => (isRunning.current = false) // the error itself is in mutation.error
    )
  }
  return { ...mutation, mutate }
}
