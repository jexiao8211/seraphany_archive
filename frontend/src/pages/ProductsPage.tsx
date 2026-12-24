import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useRef } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import ErrorState from '../components/ErrorState'
import Loading from '../components/Loading'
import PageTitle from '../components/PageTitle'
import Pagination from '../components/Pagination'
import ProductCard from '../components/ProductCard'
import ShopFilters from '../components/ShopFilters'
import { getProducts } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import { capitalize } from '../utils/format'
import { readShopFilters } from '../utils/shopFilters'

/** The shop. What is shown is kept in the address, so that Back, reload and sharing work. */
export default function ProductsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const countRef = useRef<HTMLParagraphElement>(null)

  const filters = readShopFilters(searchParams)
  const { data, isError, isPlaceholderData, refetch } = useQuery({
    queryKey: queryKeys.products.list(filters),
    queryFn: () => getProducts(filters),
    placeholderData: keepPreviousData,
  })

  /** An empty value takes the filter off. Starts again at page 1, unless the change is the page. */
  const changeFilters = (changes: Record<string, string>) =>
    setSearchParams((current) => {
      const next = new URLSearchParams(current)
      next.delete('page')
      Object.entries(changes).forEach(([name, value]) =>
        value ? next.set(name, value) : next.delete(name)
      )
      return next
    })

  const goToPage = (page: number) => {
    changeFilters({ page: page > 1 ? String(page) : '' })
    window.scrollTo(0, 0)
    countRef.current?.focus({ preventScroll: true })
  }

  const renderProducts = () => {
    if (isError) {
      return (
        <ErrorState title="Could not load products" message="Please try again in a moment.">
          <button className="button primary" onClick={() => refetch()}>
            Try again
          </button>
        </ErrorState>
      )
    }
    if (!data) return <Loading />
    if (data.items.length === 0) {
      return (
        <div className="empty-state">
          <p>{data.total > 0 ? `There is no page ${filters.page}.` : 'No products found.'}</p>
          {data.total > 0 ? (
            <button className="button primary" onClick={() => goToPage(1)}>
              Back to page 1
            </button>
          ) : (
            searchParams.size > 0 && (
              <Link to="/products" className="button primary">
                Show everything
              </Link>
            )
          )}
        </div>
      )
    }
    return (
      <>
        <div
          className={`products-grid ${isPlaceholderData ? 'updating' : ''}`}
          aria-busy={isPlaceholderData}
        >
          {data.items.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
        <Pagination
          page={filters.page ?? 1}
          limit={data.limit}
          total={data.total}
          onChange={goToPage}
        />
      </>
    )
  }

  const { search, category } = filters
  return (
    <div className="products-page">
      {(search || category) && <PageTitle>{search ?? capitalize(category ?? '')}</PageTitle>}
      {search ? (
        <div className="shop-search">
          <h1>Results for “{search}”</h1>
          <button className="shop-link" onClick={() => changeFilters({ search: '' })}>
            Clear search
          </button>
        </div>
      ) : (
        <h1 className="visually-hidden">Shop</h1>
      )}
      <ShopFilters filters={filters} onChange={changeFilters} />
      <p className="shop-count" role="status" tabIndex={-1} ref={countRef}>
        {data && `${data.total} ${data.total === 1 ? 'piece' : 'pieces'}`}
      </p>
      {renderProducts()}
    </div>
  )
}
