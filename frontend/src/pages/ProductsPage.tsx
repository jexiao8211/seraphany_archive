import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import ErrorState from '../components/ErrorState'
import Loading from '../components/Loading'
import ProductCard from '../components/ProductCard'
import { getProducts } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import { capitalize } from '../utils/format'

export default function ProductsPage() {
  const [searchParams] = useSearchParams()
  const [category, setCategory] = useState('')

  // The menu only offers categories that have something in them.
  const { data: allProducts = [] } = useQuery({
    queryKey: queryKeys.products.list(),
    queryFn: () => getProducts(),
  })
  const categories = [...new Set(allProducts.map((product) => product.category))].sort()

  const filters = {
    category: category || undefined,
    search: searchParams.get('search') || undefined,
  }
  const { data: products, isError } = useQuery({
    queryKey: queryKeys.products.list(filters),
    queryFn: () => getProducts(filters),
    placeholderData: keepPreviousData,
  })

  const renderProducts = () => {
    if (!products) {
      if (!isError) return <Loading />
      return <ErrorState title="Could not load products" message="Please try again in a moment." />
    }
    if (products.length === 0) {
      return <p className="empty-state">No products found matching your criteria.</p>
    }
    return (
      <div className="products-grid">
        {products.map((product) => (
          <ProductCard key={product.id} product={product} />
        ))}
      </div>
    )
  }

  return (
    <div className="products-page">
      <select
        value={category}
        onChange={(event) => setCategory(event.target.value)}
        className="category-filter"
        aria-label="Category"
      >
        <option value="">All Categories</option>
        {categories.map((name) => (
          <option key={name} value={name}>
            {capitalize(name)}
          </option>
        ))}
      </select>
      {renderProducts()}
    </div>
  )
}
