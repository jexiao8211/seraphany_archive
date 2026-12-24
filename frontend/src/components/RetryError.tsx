import { getErrorMessage } from '../utils/errors'
import ErrorState from './ErrorState'

interface RetryErrorProps {
  title: string
  query: { error: Error | null; isFetching: boolean; refetch: () => unknown }
  /** What to say when the API gave no reason. */
  message?: string
}

/** Shown in place of something that failed to load, with a button to try again. */
export default function RetryError({
  title,
  query: { error, isFetching, refetch },
  message = 'Please try again in a moment.',
}: RetryErrorProps) {
  return (
    <ErrorState title={title} message={getErrorMessage(error, message)}>
      <button className="button primary" onClick={() => refetch()} disabled={isFetching}>
        Try again
      </button>
    </ErrorState>
  )
}
