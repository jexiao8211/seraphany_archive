import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import ProductsPage from '../pages/admin/ProductsPage'
import * as api from '../services/api'
import { makePage, makeProduct, renderApp } from './helpers'

vi.mock('../services/api')

beforeEach(() => {
  vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('not logged in'))
  vi.mocked(api.getAdminProducts).mockResolvedValue(makePage([makeProduct({ stock: 0 })]))
  vi.mocked(api.getCategories).mockResolvedValue([])
})

it('keeps the search box and its text while new results load', async () => {
  renderApp(<ProductsPage />)
  await screen.findByText('Silk Dress')

  vi.mocked(api.getAdminProducts).mockReturnValue(new Promise(() => {})) // never finishes
  const search = screen.getByRole('searchbox')
  await userEvent.type(search, 'pearl')
  await waitFor(() =>
    expect(api.getAdminProducts).toHaveBeenLastCalledWith(
      expect.objectContaining({ search: 'pearl', page: 1 })
    )
  )
  expect(search).toBeInTheDocument()
  expect(search).toHaveFocus()
  expect(search).toHaveValue('pearl')
})

it('shows what is sold out, and removes a product only after asking', async () => {
  vi.mocked(api.deleteProduct).mockResolvedValue()
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
  renderApp(<ProductsPage />)
  expect(await screen.findByText('Sold out')).toBeInTheDocument()

  const remove = screen.getByRole('button', { name: 'Remove Silk Dress from shop' })
  await userEvent.click(remove)
  expect(api.deleteProduct).not.toHaveBeenCalled()

  confirm.mockReturnValue(true)
  await userEvent.click(remove)
  expect(api.deleteProduct).toHaveBeenCalledWith(1)
})

it('puts a removed product back', async () => {
  const removed = makeProduct({ is_available: false })
  vi.mocked(api.getAdminProducts).mockResolvedValue(makePage([removed]))
  vi.mocked(api.updateProduct).mockResolvedValue(removed)
  renderApp(<ProductsPage />, { path: '/admin/products?show=removed' })
  await userEvent.click(await screen.findByRole('button', { name: 'Put back Silk Dress' }))
  expect(api.getAdminProducts).toHaveBeenCalledWith(expect.objectContaining({ removed: true }))
  expect(api.updateProduct).toHaveBeenCalledWith(1, { is_available: true })
})

it('keeps a category that was chosen before the search began', async () => {
  renderApp(<ProductsPage />)
  await screen.findByText('Silk Dress')
  await userEvent.type(screen.getByRole('searchbox'), 'pearl')
  await userEvent.selectOptions(screen.getByLabelText('Category'), 'dresses')
  await waitFor(() =>
    expect(api.getAdminProducts).toHaveBeenLastCalledWith(
      expect.objectContaining({ search: 'pearl', category: 'dresses' })
    )
  )
})

it('does not call the list empty when only the last page is', async () => {
  vi.stubGlobal('scrollTo', vi.fn())
  vi.mocked(api.getAdminProducts).mockImplementation(async ({ page } = {}) =>
    page === 1 ? makePage([makeProduct()], 24) : { ...makePage([], 24), page: 2 }
  )
  renderApp(<ProductsPage />, { path: '/admin/products?page=2' })
  const back = await screen.findByRole('button', { name: 'Back to page 1' })
  expect(screen.queryByText('No products yet')).not.toBeInTheDocument()
  await userEvent.click(back)
  expect(await screen.findByText('Silk Dress')).toBeInTheDocument()
})
