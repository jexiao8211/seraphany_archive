import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import ErrorState from '../components/ErrorState'
import Loading from '../components/Loading'
import { CATEGORIES } from '../config/constants'
import { useToast } from '../contexts/ToastContext'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { deleteProduct, getProducts } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { Product } from '../types'
import { getErrorMessage } from '../utils/errors'
import { capitalize, formatPrice } from '../utils/format'
import { getImageUrl } from '../utils/images'

export default function AdminProductsPage() {
  const queryClient = useQueryClient()
  const { showSuccess, showError } = useToast()
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')

  const filters = {
    search: useDebouncedValue(search.trim()) || undefined,
    category: category || undefined,
  }
  const { data: products, isError } = useQuery({
    queryKey: queryKeys.products.list(filters),
    queryFn: () => getProducts(filters),
    placeholderData: keepPreviousData,
  })

  const removeProduct = useMutation({
    mutationFn: (product: Product) => deleteProduct(product.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.products.all })
      showSuccess('Product deleted')
    },
    onError: (error) => showError(getErrorMessage(error, 'Could not delete the product.')),
  })

  const handleDelete = (product: Product) => {
    if (window.confirm(`Delete "${product.name}"?`)) removeProduct.mutate(product)
  }

  const renderProducts = () => {
    if (!products) {
      if (!isError) return <Loading message="Loading products..." />
      return <ErrorState title="Could not load products" message="Please try again in a moment." />
    }
    if (products.length === 0) return <p className="empty-state">No products found</p>
    return (
      <div className="admin-table-wrapper">
        <table className="admin-table">
          <thead>
            <tr>
              <th>Image</th>
              <th>Name</th>
              <th>Category</th>
              <th>Price</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {products.map((product) => {
              const isDeleting =
                removeProduct.isPending && removeProduct.variables.id === product.id
              return (
                <tr key={product.id}>
                  <td>
                    <img
                      src={getImageUrl(product.images[0])}
                      alt=""
                      className="admin-thumbnail"
                      loading="lazy"
                    />
                  </td>
                  <td>
                    <h2 className="admin-product-name">{product.name}</h2>
                    <p className="admin-product-description">{product.description}</p>
                  </td>
                  <td>
                    <span className="badge">{capitalize(product.category)}</span>
                  </td>
                  <td className="admin-product-price">{formatPrice(product.price)}</td>
                  <td>
                    <div className="admin-row-actions">
                      <Link
                        to={`/admin/products/${product.id}/edit`}
                        className="button secondary small"
                      >
                        Edit
                      </Link>
                      <button
                        onClick={() => handleDelete(product)}
                        disabled={isDeleting}
                        className="button danger small"
                      >
                        {isDeleting ? 'Deleting...' : 'Delete'}
                      </button>
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    )
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1>Manage Products</h1>
        <Link to="/admin/products/new" className="button primary">
          Add New Product
        </Link>
      </div>

      <div className="admin-controls">
        <input
          type="search"
          placeholder="Search products..."
          aria-label="Search products"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="form-input admin-search"
        />
        <select
          value={category}
          onChange={(event) => setCategory(event.target.value)}
          aria-label="Category"
          className="form-input admin-filter"
        >
          <option value="">All Categories</option>
          {CATEGORIES.map((name) => (
            <option key={name} value={name}>
              {capitalize(name)}
            </option>
          ))}
        </select>
      </div>

      {renderProducts()}
    </div>
  )
}
