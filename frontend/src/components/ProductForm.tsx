import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { CATEGORIES } from '../config/constants'
import type { Product, ProductData } from '../types'
import { capitalize } from '../utils/format'
import { FormField, TextField } from './FormField'
import ImageUpload from './ImageUpload'

interface ProductFormProps {
  /** The product to edit. Leave out to create a new one. */
  product?: Product
  submitLabel: string
  isSaving: boolean
  onSubmit: (data: ProductData) => void
}

type Errors = Partial<Record<'name' | 'description' | 'price' | 'category', string>>

function validate(data: ProductData): Errors {
  const errors: Errors = {}
  if (!data.name) errors.name = 'Product name is required'
  if (!data.description) errors.description = 'Product description is required'
  if (!(data.price > 0)) errors.price = 'Price must be a positive number'
  if (!data.category) errors.category = 'Category is required'
  return errors
}

export default function ProductForm({
  product,
  submitLabel,
  isSaving,
  onSubmit,
}: ProductFormProps) {
  const [images, setImages] = useState(product?.images ?? [])
  const [isUploading, setIsUploading] = useState(false)
  const [errors, setErrors] = useState<Errors>({})

  // Keep a category that is no longer on offer, rather than blanking it when an old item is edited.
  const categories =
    product && !CATEGORIES.includes(product.category)
      ? [...CATEGORIES, product.category]
      : CATEGORIES

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const text = (name: string) => String(form.get(name)).trim()
    const data: ProductData = {
      name: text('name'),
      description: text('description'),
      price: parseFloat(text('price')),
      category: text('category'),
      images,
    }
    const found = validate(data)
    setErrors(found)
    if (Object.keys(found).length === 0) onSubmit(data)
  }

  return (
    <form onSubmit={handleSubmit} className="product-form card" noValidate>
      <TextField
        label="Product Name *"
        name="name"
        defaultValue={product?.name}
        placeholder="Enter product name"
        error={errors.name}
      />

      <FormField label="Description *" htmlFor="description" error={errors.description}>
        <textarea
          id="description"
          name="description"
          className="form-input"
          rows={4}
          defaultValue={product?.description}
          placeholder="Enter product description"
          aria-invalid={!!errors.description}
        />
      </FormField>

      <div className="form-row">
        <TextField
          label="Price *"
          name="price"
          type="number"
          step="0.01"
          min="0"
          defaultValue={product?.price}
          placeholder="0.00"
          error={errors.price}
        />
        <FormField label="Category *" htmlFor="category" error={errors.category}>
          <select
            id="category"
            name="category"
            className="form-input"
            defaultValue={product?.category ?? ''}
            aria-invalid={!!errors.category}
          >
            <option value="">Select a category</option>
            {categories.map((category) => (
              <option key={category} value={category}>
                {capitalize(category)}
              </option>
            ))}
          </select>
        </FormField>
      </div>

      <ImageUpload
        images={images}
        setImages={setImages}
        isUploading={isUploading}
        setIsUploading={setIsUploading}
      />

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
