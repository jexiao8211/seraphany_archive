import { Link } from 'react-router-dom'
import { isNotFound } from '../utils/errors'
import ErrorState from './ErrorState'

interface LoadErrorProps {
  /** What failed to load, such as "product" or "order". */
  item: string
  /** Why. Null when the address had no usable id, so nothing was requested. */
  error: Error | null
  backTo: string
  backLabel: string
}

/** Shown when a single item's page can't load. Tells a missing item from a server problem. */
export default function LoadError({ item, error, backTo, backLabel }: LoadErrorProps) {
  const isMissing = error === null || isNotFound(error)
  return (
    <ErrorState
      title={isMissing ? `This ${item} was not found` : `Could not load this ${item}`}
      message={isMissing ? 'It may have been removed.' : 'Please try again in a moment.'}
    >
      <Link to={backTo} className="button primary">
        {backLabel}
      </Link>
    </ErrorState>
  )
}
