import { Link } from 'react-router-dom'
import ErrorState from '../components/ErrorState'
import PageTitle from '../components/PageTitle'

export default function NotFoundPage() {
  return (
    <>
      <PageTitle>Page not found</PageTitle>
      <ErrorState title="Page not found" message="There is nothing at this address.">
        <Link to="/" className="button primary">
          Back to the shop
        </Link>
      </ErrorState>
    </>
  )
}
