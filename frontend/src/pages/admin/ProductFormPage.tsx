import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import AdminPage from '../../components/admin/AdminPage'
import { useAdminMutation } from '../../components/admin/useAdminMutation'
import Loading from '../../components/Loading'
import LoadError from '../../components/LoadError'
import ProductForm from '../../components/ProductForm'
import { useToast } from '../../contexts/ToastContext'
import { createProduct, getProduct, updateProduct } from '../../services/api'
import { queryKeys } from '../../services/queryKeys'
import type { Product, ProductData } from '../../types'

/** The fields that were really edited. The stock above all must not go back to an old number. */
function getChanges(before: Product, after: ProductData): Partial<ProductData> {
  return Object.fromEntries(
    Object.entries(after).filter(
      ([field, value]) =>
        JSON.stringify(value) !== JSON.stringify(before[field as keyof ProductData])
    )
  )
}

/** The form page itself: edits a product, or creates a new one when there is none. */
function ProductEditor({ product }: { product?: Product }) {
  const navigate = useNavigate()
  const { showSuccess } = useToast()
  // What the form was filled in with, whatever is loaded later.
  const [original] = useState(product)

  const save = useAdminMutation({
    mutationFn: async (data: ProductData) => {
      if (!original) return createProduct(data)
      const changes = getChanges(original, data)
      return Object.keys(changes).length > 0 ? updateProduct(original.id, changes) : original
    },
    changes: [queryKeys.products.all],
    onSuccess: () => {
      showSuccess(original ? 'Product saved' : 'Product added')
      navigate('/admin/products')
    },
  })

  return (
    <AdminPage title={original ? 'Edit product' : 'New product'}>
      <ProductForm
        product={original}
        submitLabel={original ? 'Save' : 'Add product'}
        isSaving={save.isPending}
        error={save.error}
        onSubmit={save.mutate}
      />
    </AdminPage>
  )
}

/** Edits the product whose id is in the address, or creates one when there is no id. */
export default function ProductFormPage() {
  const { id: idText } = useParams()
  const id = Number(idText)
  // Not the shop's cached copy: editing starts from what is true now.
  const {
    data: product,
    isLoading,
    error,
  } = useQuery({
    queryKey: [...queryKeys.products.detail(id), 'edit'],
    queryFn: () => getProduct(id),
    enabled: id > 0,
    gcTime: 0,
  })

  if (idText === undefined) return <ProductEditor key="new" />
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
