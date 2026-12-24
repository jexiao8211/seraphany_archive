import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { CATEGORIES } from '../config/constants'
import type { Product, ProductData } from '../types'
import { capitalize } from '../utils/format'
import { focusFirst, isPrice, isWholeNumber, readForm } from './admin/fields'
import { FormField, TextField } from './FormField'
import { FormError } from './FormMessage'
import ImageUpload from './ImageUpload'

const MAX_STOCK = 10_000

interface ProductFormProps {
  /** The product to edit. Leave out to create a new one. */
  product?: Product
  submitLabel: string
  isSaving: boolean
  /** Why saving failed. */
  error?: Error | null
  onSubmit: (data: ProductData) => void
}

type Errors = Partial<Record<'name' | 'description' | 'price' | 'stock' | 'category', string>>

/** The problems, in the order of the form. */
function validate(read: (name: string) => string): Errors {
  const errors: Errors = {}
  if (!read('name')) errors.name = 'Product name is required'
  if (!read('description')) errors.description = 'Product description is required'
  if (!isPrice(read('price')) || Number(read('price')) === 0) {
    errors.price = 'Price must be more than 0, such as 45 or 45.50'
  }
  if (!isWholeNumber(read('stock'), MAX_STOCK)) {
    errors.stock = 'Stock must be a whole number, 0 or more'
  }
  if (!read('category')) errors.category = 'Category is required'
  return errors
}

export default function ProductForm({
  product,
  submitLabel,
  isSaving,
  error = null,
  onSubmit,
}: ProductFormProps) {
  const [images, setImages] = useState(product?.images ?? [])
  const [isUploading, setIsUploading] = useState(false)
  const [isEdited, setIsEdited] = useState(false)
  const [errors, setErrors] = useState<Errors>({})

  // Asks before closing or reloading the browser tab throws the changes away.
  useEffect(() => {
    if (!isEdited) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [isEdited])

  // Keep a category that is no longer on offer, rather than blanking it when an old item is edited.
  const categories =
    product && !CATEGORIES.includes(product.category)
      ? [...CATEGORIES, product.category]
      : CATEGORIES

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const read = readForm(event.currentTarget)
    const found = validate(read)
    setErrors(found)
    focusFirst(event.currentTarget, found)
    if (Object.keys(found).length > 0) return
    onSubmit({
      name: read('name'),
      description: read('description'),
      price: Number(read('price')),
      category: read('category'),
      images,
      stock: Number(read('stock')),
    })
  }

  return (
    <form
      onSubmit={handleSubmit}
      onChange={() => setIsEdited(true)}
      className="product-form card"
      noValidate
    >
      <TextField
        label="Name"
        name="name"
        defaultValue={product?.name}
        maxLength={200}
        error={errors.name}
      />

      <FormField label="Description" htmlFor="description" error={errors.description}>
        <textarea
          id="description"
          name="description"
          className="form-input"
          rows={5}
          defaultValue={product?.description}
          maxLength={10_000}
          aria-invalid={!!errors.description}
          aria-describedby={errors.description && 'description-error'}
        />
      </FormField>

      <div className="form-row">
        <TextField
          label="Price ($)"
          name="price"
          type="number"
          step="0.01"
          min="0"
          defaultValue={product?.price.toFixed(2)}
          error={errors.price}
        />
        <TextField
          label="Stock"
          name="stock"
          type="number"
          step="1"
          min="0"
          defaultValue={product?.stock ?? 1}
          error={errors.stock}
          hint="Goes down by itself when one is sold"
        />
      </div>

      <FormField label="Category" htmlFor="category" error={errors.category}>
        <select
          id="category"
          name="category"
          className="form-input"
          defaultValue={product?.category ?? ''}
          aria-invalid={!!errors.category}
          aria-describedby={errors.category && 'category-error'}
        >
          <option value="">Select a category</option>
          {categories.map((category) => (
            <option key={category} value={category}>
              {capitalize(category)}
            </option>
          ))}
        </select>
      </FormField>

      <ImageUpload
        images={images}
        setImages={(change) => {
          setImages(change)
          setIsEdited(true)
        }}
        isUploading={isUploading}
        setIsUploading={setIsUploading}
      />

      <FormError error={error} fallback="Could not save the product." />
      <div className="form-actions">
        <Link to="/admin/products" className="button secondary">
          Cancel
        </Link>
        <button type="submit" disabled={isSaving || isUploading} className="button primary">
          {isSaving ? 'Saving...' : submitLabel}
        </button>
      </div>
    </form>
  )
}
