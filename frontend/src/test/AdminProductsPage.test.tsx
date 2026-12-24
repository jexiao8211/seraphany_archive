import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import AdminProductsPage from '../pages/AdminProductsPage'
import * as api from '../services/api'
import { makeProduct, renderApp } from './helpers'

vi.mock('../services/api')

it('keeps the search box and its text while new results load', async () => {
  vi.mocked(api.getProducts).mockResolvedValueOnce([makeProduct()])
  renderApp(<AdminProductsPage />)
  await screen.findByText('Silk Dress')

  vi.mocked(api.getProducts).mockReturnValue(new Promise(() => {})) // never finishes
  const search = screen.getByRole('searchbox')
  await userEvent.type(search, 'pearl')
  await waitFor(() =>
    expect(api.getProducts).toHaveBeenLastCalledWith({ search: 'pearl', category: undefined })
  )
  expect(search).toBeInTheDocument()
  expect(search).toHaveFocus()
  expect(search).toHaveValue('pearl')
})
