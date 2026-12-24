import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import { API_BASE_URL } from '../config/constants'
import CartPage from '../pages/CartPage'
import ProductDetailPage from '../pages/ProductDetailPage'
import * as api from '../services/api'
import { PLACEHOLDER_IMAGE } from '../utils/images'
import { makeProduct, renderApp } from './helpers'

vi.mock('../services/api')

it.each([
  [['/uploads/products/a.jpg'], `${API_BASE_URL}/uploads/products/a.jpg`],
  [[], PLACEHOLDER_IMAGE],
])('shows the photo of an item added from its page: %j', async (images, expected) => {
  const product = makeProduct({ images })
  vi.mocked(api.getProduct).mockResolvedValue(product)
  vi.mocked(api.getProducts).mockResolvedValue([])
  const { unmount } = renderApp(
    <Routes>
      <Route path="/products/:id" element={<ProductDetailPage />} />
    </Routes>,
    { path: '/products/1' }
  )
  await userEvent.click(await screen.findByRole('button', { name: /add to cart/i }))
  unmount()
  renderApp(<CartPage />)
  expect(screen.getByAltText(product.name)).toHaveAttribute('src', expected)
})
