import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { beforeEach, expect, it, vi } from 'vitest'
import ProductForm from '../components/ProductForm'
import ProductFormPage from '../pages/admin/ProductFormPage'
import * as api from '../services/api'
import { makeProduct, refusal, renderApp } from './helpers'

vi.mock('../services/api')

const photo = new File(['x'], 'dress.png', { type: 'image/png' })
const fileInput = () => document.querySelector<HTMLInputElement>('input[type=file]')!

beforeEach(() => {
  vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('not logged in'))
})

function renderEditPage() {
  renderApp(
    <Routes>
      <Route path="/admin/products/:id/edit" element={<ProductFormPage />} />
      <Route path="*" element="The list" />
    </Routes>,
    { path: '/admin/products/1/edit' }
  )
}

it('explains what is missing instead of submitting', async () => {
  const onSubmit = vi.fn()
  renderApp(<ProductForm isSaving={false} onSubmit={onSubmit} />)
  await userEvent.clear(screen.getByLabelText('Stock'))
  await userEvent.type(screen.getByLabelText('Stock'), '1.5')
  await userEvent.click(screen.getByRole('button', { name: 'Add product' }))
  expect(screen.getByText('Product name is required')).toBeInTheDocument()
  expect(screen.getByText(/price must be more than 0/i)).toBeInTheDocument()
  expect(screen.getByText(/stock must be a whole number/i)).toBeInTheDocument()
  expect(screen.getByLabelText('Name')).toHaveFocus()
  expect(onSubmit).not.toHaveBeenCalled()
})

it('saves a photo that was only picked, with no separate upload step', async () => {
  vi.mocked(api.uploadProductImages).mockResolvedValue({
    uploaded_paths: ['/uploads/products/new.png'],
    errors: ['broken.png: not a picture'],
  })
  const onSubmit = vi.fn()
  const { id, is_available, ...data } = makeProduct()
  renderApp(
    <ProductForm product={{ id, is_available, ...data }} isSaving={false} onSubmit={onSubmit} />
  )
  await userEvent.upload(fileInput(), photo)
  await screen.findByRole('img', { name: 'Photo 2' })
  expect(screen.getByRole('alert')).toHaveTextContent('broken.png: not a picture')
  await userEvent.click(screen.getByRole('button', { name: 'Move photo 2 left' }))
  await userEvent.click(screen.getByRole('button', { name: 'Save' }))

  expect(onSubmit).toHaveBeenCalledWith({
    ...data,
    images: ['/uploads/products/new.png', ...data.images],
  })
})

it('cannot be submitted while a photo is still uploading', async () => {
  vi.mocked(api.uploadProductImages).mockReturnValue(new Promise(() => {}))
  renderApp(<ProductForm isSaving={false} onSubmit={vi.fn()} />)
  await userEvent.upload(fileInput(), photo)
  expect(screen.getByRole('button', { name: 'Add product' })).toBeDisabled()
})

it('sends only what was edited, so that a sale in the meantime keeps its stock', async () => {
  const product = makeProduct({ stock: 3, category: 'kimonos' })
  vi.mocked(api.getProduct).mockResolvedValue(product)
  vi.mocked(api.updateProduct).mockResolvedValue(product)
  renderEditPage()
  await userEvent.clear(await screen.findByLabelText('Price ($)'))
  await userEvent.type(screen.getByLabelText('Price ($)'), '99.50')
  await userEvent.click(screen.getByRole('button', { name: 'Save' }))
  await screen.findByText('The list')
  expect(api.updateProduct).toHaveBeenCalledWith(1, { price: 99.5 })
})

it('saves once when Save is double-clicked', async () => {
  vi.mocked(api.getProduct).mockResolvedValue(makeProduct())
  vi.mocked(api.updateProduct).mockReturnValue(new Promise(() => {}))
  renderEditPage()
  await userEvent.type(await screen.findByLabelText('Name'), ' II')
  const save = screen.getByRole('button', { name: 'Save' })
  save.click()
  save.click()
  await waitFor(() => expect(save).toBeDisabled())
  expect(api.updateProduct).toHaveBeenCalledTimes(1)
})

it('says so when a photo is gone, and keeps what was typed', async () => {
  const problem = 'A photo is no longer there. Remove it and upload it again.'
  vi.mocked(api.getProduct).mockResolvedValue(makeProduct())
  vi.mocked(api.updateProduct).mockRejectedValue(refusal(problem))
  renderEditPage()
  await userEvent.type(await screen.findByLabelText('Name'), ' II')
  await userEvent.click(screen.getByRole('button', { name: 'Save' }))
  expect(await screen.findByRole('alert')).toHaveTextContent(problem)
  expect(screen.getByLabelText('Name')).toHaveValue('Silk Dress II')
})
