import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { getProducts } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import { formatPrice } from '../utils/format'
import { getImageUrl } from '../utils/images'

const MAX_RESULTS = 8

/** The header's search input, with matching products listed under it as you type. */
export default function SearchBox({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate()
  const [text, setText] = useState('')
  const search = text.trim()
  const resultsPath = `/products?search=${encodeURIComponent(search)}`

  const filters = { search: useDebouncedValue(search), limit: MAX_RESULTS }
  const { data: products, isError } = useQuery({
    queryKey: queryKeys.products.list(filters),
    queryFn: () => getProducts(filters),
    enabled: filters.search !== '',
    placeholderData: keepPreviousData,
  })

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    if (!search) return
    navigate(resultsPath)
    onClose()
  }

  const renderResults = () => {
    if (isError) return <p className="search-message">Search is not working right now</p>
    if (!products) return <p className="search-message">Searching...</p>
    if (products.length === 0) return <p className="search-message">No products found</p>
    return (
      <>
        {products.map((product) => (
          <Link
            key={product.id}
            to={`/products/${product.id}`}
            className="search-result"
            onClick={onClose}
          >
            <img src={getImageUrl(product.images[0])} alt="" className="search-result-image" />
            <div>
              <div>{product.name}</div>
              <div className="search-result-price">{formatPrice(product.price)}</div>
            </div>
          </Link>
        ))}
        {products.length === MAX_RESULTS && (
          <Link to={resultsPath} className="search-view-all" onClick={onClose}>
            View all results for "{search}"
          </Link>
        )}
      </>
    )
  }

  return (
    <div className="search-box" onKeyDown={(event) => event.key === 'Escape' && onClose()}>
      <form onSubmit={handleSubmit} className="search-form" role="search">
        <input
          type="text"
          placeholder="Search..."
          aria-label="Search products"
          value={text}
          onChange={(event) => setText(event.target.value)}
          className="search-input"
          autoFocus
        />
        <button type="button" onClick={onClose} className="search-close" aria-label="Close search">
          ✕
        </button>
      </form>
      {search && <div className="search-dropdown">{renderResults()}</div>}
    </div>
  )
}
