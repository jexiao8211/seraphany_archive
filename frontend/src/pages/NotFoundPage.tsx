import { Link } from 'react-router-dom'
import ErrorState from '../components/ErrorState'

export default function NotFoundPage() {
  return (
    <ErrorState title="Page not found" message="There is nothing at this address.">
      <Link to="/" className="button primary">
        Back to the shop
      </Link>
    </ErrorState>
  )
}
