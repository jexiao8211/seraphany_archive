import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { FormEvent, KeyboardEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { getProducts } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import { formatPrice } from '../utils/format'
import { getThumbnailUrl } from '../utils/images'

const MAX_RESULTS = 8

interface SearchBoxProps {
  onNavigate: () => void
  /** Closed without opening a result. */
  onDismiss: () => void
}

/** The up and down arrows go through the input and the results under it. */
function handleArrowKeys(event: KeyboardEvent<HTMLElement>) {
  if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
  event.preventDefault()
  const stops = [...event.currentTarget.querySelectorAll<HTMLElement>('input, a')]
  const current = stops.indexOf(document.activeElement as HTMLElement)
  stops[current + (event.key === 'ArrowDown' ? 1 : -1)]?.focus()
}

/** The header's search input, with matching products listed under it as you type. */
export default function SearchBox({ onNavigate, onDismiss }: SearchBoxProps) {
  const navigate = useNavigate()
  const [text, setText] = useState('')
  const search = text.trim()
  const resultsPath = `/products?search=${encodeURIComponent(search)}`

  const filters = { search: useDebouncedValue(search), limit: MAX_RESULTS }
  const { data, isError } = useQuery({
    queryKey: queryKeys.products.list(filters),
    queryFn: () => getProducts(filters),
    enabled: filters.search !== '',
    placeholderData: keepPreviousData,
  })

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    if (!search) return
    navigate(resultsPath)
    onNavigate()
  }

  const renderResults = () => {
    if (isError) return <p className="search-message">Search is not working right now</p>
    if (!data) return <p className="search-message">Searching...</p>
    if (data.items.length === 0) return <p className="search-message">No products found</p>
    return (
      <>
        {data.items.map((product) => (
          <Link
            key={product.id}
            to={`/products/${product.id}`}
            className="search-result"
            onClick={onNavigate}
          >
            <img src={getThumbnailUrl(product.images[0])} alt="" className="search-result-image" />
            <div>
              <div>{product.name}</div>
              <div className="search-result-price">
                {product.stock === 0 ? 'Sold out' : formatPrice(product.price)}
              </div>
            </div>
          </Link>
        ))}
        {data.total > MAX_RESULTS && (
          <Link to={resultsPath} className="search-view-all" onClick={onNavigate}>
            View all {data.total} results
          </Link>
        )}
      </>
    )
  }

  return (
    <div className="search-box" onKeyDown={handleArrowKeys}>
      <form onSubmit={handleSubmit} className="search-form" role="search">
        <input
          type="text"
          placeholder="Search..."
          aria-label="Search products"
          maxLength={200}
          value={text}
          onChange={(event) => setText(event.target.value)}
          className="search-input"
          autoFocus
        />
        <button
          type="button"
          onClick={onDismiss}
          className="search-close"
          aria-label="Close search"
        >
          ✕
        </button>
      </form>
      {search && <div className="search-dropdown">{renderResults()}</div>}
      <p className="visually-hidden" role="status">
        {search && data && `${data.total} results`}
      </p>
    </div>
  )
}
