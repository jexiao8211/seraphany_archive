import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { getCategories } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { ProductFilters } from '../types'
import { capitalize } from '../utils/format'
import { SORTS } from '../utils/shopFilters'
import { TextField } from './FormField'

interface ShopFiltersProps {
  filters: ProductFilters
  /** Gets the names used in the address. An empty value takes that filter off. */
  onChange: (changes: Record<string, string>) => void
}

/** Category and sorting, with the less used filters behind a button. */
export default function ShopFilters({ filters, onChange }: ShopFiltersProps) {
  const [isOpen, setIsOpen] = useState(false)
  const { data: categories = [] } = useQuery({
    queryKey: queryKeys.products.categories,
    queryFn: getCategories,
  })
  const { category = '', sort = 'newest', min_price, max_price, in_stock = false } = filters
  // The chosen one is listed even while the list loads, or when its last product is gone.
  const options = [...new Set([...categories, ...(category ? [category] : [])])].sort()

  const hasPrice = min_price !== undefined || max_price !== undefined
  const activeCount = Number(hasPrice) + Number(in_stock)

  return (
    <div className="shop-filters">
      <div className="shop-filters-row">
        <select
          value={category}
          onChange={(event) => onChange({ category: event.target.value })}
          className="shop-select"
          aria-label="Category"
        >
          <option value="">All Categories</option>
          {options.map((name) => (
            <option key={name} value={name}>
              {capitalize(name)}
            </option>
          ))}
        </select>
        <select
          value={sort}
          onChange={({ target }) =>
            onChange({ sort: target.value === 'newest' ? '' : target.value })
          }
          className="shop-select"
          aria-label="Sort by"
        >
          {Object.entries(SORTS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        <button className="shop-link" onClick={() => setIsOpen(!isOpen)} aria-expanded={isOpen}>
          {activeCount > 0 ? `Filters (${activeCount})` : 'Filters'}
        </button>
      </div>

      {isOpen && (
        <div className="shop-filters-more">
          <PriceFilter min={min_price} max={max_price} onChange={onChange} />
          <label className="shop-checkbox">
            <input
              type="checkbox"
              checked={in_stock}
              onChange={(event) => onChange({ in_stock: event.target.checked ? 'true' : '' })}
            />
            Hide sold out
          </label>
          {activeCount > 0 && (
            <button
              className="shop-link"
              onClick={() => onChange({ min_price: '', max_price: '', in_stock: '' })}
            >
              Clear filters
            </button>
          )}
        </div>
      )}
    </div>
  )
}

interface PriceFilterProps {
  min?: number
  max?: number
  onChange: ShopFiltersProps['onChange']
}

function PriceFilter({ min, max, onChange }: PriceFilterProps) {
  const [low, setLow] = useState('')
  const [high, setHigh] = useState('')

  // The address can also change by going back, or by clearing the filters.
  useEffect(() => {
    setLow(min?.toString() ?? '')
    setHigh(max?.toString() ?? '')
  }, [min, max])

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    const isSwapped = low !== '' && high !== '' && Number(low) > Number(high)
    onChange(isSwapped ? { min_price: high, max_price: low } : { min_price: low, max_price: high })
  }

  const inputProps = {
    type: 'number',
    inputMode: 'decimal',
    min: 0,
    max: 99_999_999,
    step: 0.01,
  } as const
  return (
    <form onSubmit={handleSubmit} className="price-filter">
      <TextField
        label="Price from"
        name="min_price"
        value={low}
        onChange={(event) => setLow(event.target.value)}
        {...inputProps}
      />
      <TextField
        label="Price to"
        name="max_price"
        value={high}
        onChange={(event) => setHigh(event.target.value)}
        {...inputProps}
      />
      <button type="submit" className="button secondary small">
        Apply
      </button>
    </form>
  )
}
