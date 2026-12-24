import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import Loading from '../components/Loading'
import LoadError from '../components/LoadError'
import ProductForm from '../components/ProductForm'
import { useToast } from '../contexts/ToastContext'
import { useProduct } from '../hooks/useProduct'
import { createProduct, updateProduct } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { Product, ProductData } from '../types'
import { getErrorMessage } from '../utils/errors'

/** The form page itself: edits `product`, or creates a new product when there is none. */
function ProductEditor({ product }: { product?: Product }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { showSuccess, showError } = useToast()

  const save = useMutation({
    mutationFn: (data: ProductData) =>
      product ? updateProduct(product.id, data) : createProduct(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.products.all })
      showSuccess(product ? 'Product updated' : 'Product created')
      navigate('/admin/products')
    },
    onError: (error) => showError(getErrorMessage(error, 'Could not save the product.')),
  })

  return (
    <div className="page">
      <div className="page-header">
        <h1>{product ? 'Edit Product' : 'Create New Product'}</h1>
        <Link to="/admin/products" className="button secondary">
          Back to Products
        </Link>
      </div>
      <ProductForm
        product={product}
        submitLabel={product ? 'Update Product' : 'Create Product'}
        isSaving={save.isPending}
        onSubmit={save.mutate}
      />
    </div>
  )
}

export function AdminProductCreatePage() {
  return <ProductEditor />
}

export function AdminProductEditPage() {
  const { data: product, isLoading, error } = useProduct()

  if (isLoading) return <Loading message="Loading product..." />
  if (!product) {
    return (
      <LoadError
        item="product"
        error={error}
        backTo="/admin/products"
        backLabel="Back to Products"
      />
    )
  }
  return <ProductEditor key={product.id} product={product} />
}
