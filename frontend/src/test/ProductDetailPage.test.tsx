import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ProductDetailPage from '../pages/ProductDetailPage'
import * as api from '../services/api'
import type { Product } from '../types'
import { makePage, makeProduct, renderApp } from './helpers'

vi.mock('../services/api')

const renderProduct = (overrides: Partial<Product> = {}) => {
  vi.mocked(api.getProduct).mockResolvedValue(makeProduct(overrides))
  return renderApp(
    <Routes>
      <Route path="/products/:id" element={<ProductDetailPage />} />
    </Routes>,
    { path: '/products/1' }
  )
}

describe('ProductDetailPage', () => {
  beforeEach(() => {
    vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('guest'))
    vi.mocked(api.getProducts).mockResolvedValue(makePage([]))
  })

  it('stops adding once the cart holds all there is, and shows the way to the cart', async () => {
    renderProduct({ stock: 2 })
    expect(await screen.findByText('Only 2 left')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'View cart' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Add to cart' }))
    expect(screen.getByRole('link', { name: 'View cart' })).toHaveAttribute('href', '/cart')
    await userEvent.click(screen.getByRole('button', { name: 'Add to cart' }))
    expect(screen.getByRole('button', { name: 'In your cart' })).toBeDisabled()
  })

  it('counts a double click once', async () => {
    renderProduct({ stock: 5 })
    await userEvent.dblClick(await screen.findByRole('button', { name: 'Add to cart' }))
    expect(JSON.parse(localStorage.getItem('seraphany_cart')!)[0].quantity).toBe(1)
  })

  it('does not sell what is sold out or removed', async () => {
    const { unmount } = renderProduct({ stock: 0 })
    expect(await screen.findByRole('button', { name: 'Sold out' })).toBeDisabled()
    unmount()

    renderProduct({ is_available: false })
    expect(await screen.findByText('This piece is no longer in the shop.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Add to cart' })).not.toBeInTheDocument()
  })
})
