import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import ProductForm from '../components/ProductForm'
import * as api from '../services/api'
import { makeProduct, renderApp } from './helpers'

vi.mock('../services/api')

const photo = new File(['x'], 'dress.png', { type: 'image/png' })
const fileInput = () => document.querySelector<HTMLInputElement>('input[type=file]')!

it('explains what is missing instead of submitting', async () => {
  const onSubmit = vi.fn()
  renderApp(<ProductForm submitLabel="Create" isSaving={false} onSubmit={onSubmit} />)
  await userEvent.click(screen.getByRole('button', { name: 'Create' }))
  expect(screen.getByText('Product name is required')).toBeInTheDocument()
  expect(screen.getByText('Price must be a positive number')).toBeInTheDocument()
  expect(onSubmit).not.toHaveBeenCalled()
})

it('saves a photo that was only picked, with no separate upload step', async () => {
  vi.mocked(api.uploadProductImages).mockResolvedValue({
    uploaded_paths: ['/uploads/products/new.png'],
    errors: [],
  })
  const onSubmit = vi.fn()
  const product = makeProduct()
  renderApp(
    <ProductForm product={product} submitLabel="Save" isSaving={false} onSubmit={onSubmit} />
  )
  await userEvent.upload(fileInput(), photo)
  await screen.findByRole('img', { name: 'Product 2' })
  await userEvent.click(screen.getByRole('button', { name: 'Save' }))

  expect(onSubmit).toHaveBeenCalledWith({
    name: product.name,
    description: product.description,
    price: product.price,
    category: product.category,
    images: [...product.images, '/uploads/products/new.png'],
  })
})

it('cannot be submitted while a photo is still uploading', async () => {
  vi.mocked(api.uploadProductImages).mockReturnValue(new Promise(() => {}))
  renderApp(<ProductForm submitLabel="Save" isSaving={false} onSubmit={vi.fn()} />)
  await userEvent.upload(fileInput(), photo)
  expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
})
