import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ProductsPage from '../pages/ProductsPage'
import * as api from '../services/api'
import { makeProduct, renderApp } from './helpers'

vi.mock('../services/api')

const dress = makeProduct()
const bag = makeProduct({ id: 2, name: 'Leather Bag', category: 'bags' })

describe('ProductsPage', () => {
  beforeEach(() => {
    vi.mocked(api.getProducts).mockImplementation(async ({ category } = {}) =>
      [dress, bag].filter((product) => !category || product.category === category)
    )
  })

  it('lists products with their price', async () => {
    renderApp(<ProductsPage />)
    expect(await screen.findByText('Silk Dress')).toBeInTheDocument()
    expect(screen.getAllByText('$120.00')).toHaveLength(2)
  })

  it('filters by category', async () => {
    renderApp(<ProductsPage />)
    await screen.findByText('Silk Dress')
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Category' }), 'bags')
    await waitFor(() => expect(screen.queryByText('Silk Dress')).not.toBeInTheDocument())
    expect(screen.getByText('Leather Bag')).toBeInTheDocument()
  })

  it('passes the search in the address to the API', async () => {
    renderApp(<ProductsPage />, { path: '/products?search=silk' })
    await screen.findByText('Silk Dress')
    expect(api.getProducts).toHaveBeenCalledWith({ search: 'silk' })
  })

  it('says so when nothing matches, and when loading fails', async () => {
    vi.mocked(api.getProducts).mockResolvedValue([])
    const { unmount } = renderApp(<ProductsPage />)
    expect(await screen.findByText(/no products found/i)).toBeInTheDocument()
    unmount()

    vi.mocked(api.getProducts).mockRejectedValue(new Error('offline'))
    renderApp(<ProductsPage />)
    expect(await screen.findByText('Could not load products')).toBeInTheDocument()
  })
})
