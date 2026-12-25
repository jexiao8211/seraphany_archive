import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ProductsPage from '../pages/ProductsPage'
import * as api from '../services/api'
import { makePage, makeProduct, renderApp } from './helpers'

vi.mock('../services/api')

const dress = makeProduct()
const bag = makeProduct({ id: 2, name: 'Leather Bag', category: 'bags', stock: 0 })

const Address = () => <output>{useLocation().search}</output>
const renderShop = (path = '/products') =>
  renderApp(
    <>
      <ProductsPage />
      <Address />
    </>,
    { path }
  )
const address = () => screen.getByText(/^(\?.*)?$/, { selector: 'output' }).textContent

describe('ProductsPage', () => {
  beforeEach(() => {
    vi.stubGlobal('scrollTo', vi.fn())
    vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('guest'))
    vi.mocked(api.getCategories).mockResolvedValue(['bags', 'dresses'])
    vi.mocked(api.getProducts).mockImplementation(async ({ category } = {}) =>
      makePage([dress, bag].filter((product) => !category || product.category === category))
    )
  })

  it('lists products with their price, and marks what is sold out', async () => {
    renderShop()
    expect(await screen.findByRole('link', { name: /silk dress/i })).not.toHaveTextContent(
      'Sold out'
    )
    expect(screen.getByRole('link', { name: /leather bag/i })).toHaveTextContent('Sold out')
    expect(screen.getAllByText('$120.00')).toHaveLength(2)
  })

  it('keeps the filters in the address, and starts again at page 1', async () => {
    renderShop('/products?page=2&search=a')
    await screen.findByText('Silk Dress')
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Category' }), 'bags')
    await waitFor(() => expect(screen.queryByText('Silk Dress')).not.toBeInTheDocument())
    expect(screen.getByText('Leather Bag')).toBeInTheDocument()
    expect(address()).toBe('?search=a&category=bags')

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Sort by' }), 'price_asc')
    await userEvent.click(screen.getByRole('button', { name: 'Filters' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Hide sold out' }))
    expect(address()).toBe('?search=a&category=bags&sort=price_asc&in_stock=true')
    expect(api.getProducts).toHaveBeenLastCalledWith({
      page: 1,
      search: 'a',
      category: 'bags',
      sort: 'price_asc',
      in_stock: true,
    })
  })

  it('takes a price range, also when it is typed the wrong way round', async () => {
    renderShop()
    await userEvent.click(await screen.findByRole('button', { name: 'Filters' }))
    await userEvent.type(screen.getByLabelText('Price from'), '200')
    await userEvent.type(screen.getByLabelText('Price to'), '50.50{Enter}')
    expect(address()).toBe('?min_price=50.50&max_price=200')
    expect(screen.getByRole('button', { name: 'Filters (1)' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
    expect(address()).toBe('')
    expect(screen.getByLabelText('Price from')).toHaveValue(null)
  })

  it('understands prices such as .5 and 1e3', async () => {
    renderShop()
    await userEvent.click(await screen.findByRole('button', { name: 'Filters' }))
    await userEvent.type(screen.getByLabelText('Price from'), '.5')
    await userEvent.type(screen.getByLabelText('Price to'), '1e3{Enter}')
    expect(address()).toBe('?min_price=0.5&max_price=1000')
  })

  it('ignores what makes no sense in the address', async () => {
    renderShop('/products?page=0&sort=toString&min_price=cheap&max_price=1.005&in_stock=maybe')
    await screen.findByText('Silk Dress')
    expect(api.getProducts).toHaveBeenCalledWith({ page: 1 })
  })

  it('offers a way back from a page past the end', async () => {
    vi.mocked(api.getProducts).mockImplementation(async ({ page } = {}) =>
      page === 1 ? makePage([dress, bag]) : makePage([], 2)
    )
    renderShop('/products?page=9')
    await userEvent.click(await screen.findByRole('button', { name: 'Back to page 1' }))
    expect(await screen.findByText('Silk Dress')).toBeInTheDocument()
    expect(address()).toBe('')
  })

  it('says so when nothing matches, and when loading fails', async () => {
    vi.mocked(api.getProducts).mockResolvedValue(makePage([]))
    const { unmount } = renderShop('/products?search=zzz')
    expect(await screen.findByText(/no products found/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Show everything' })).toBeInTheDocument()
    unmount()

    vi.mocked(api.getProducts).mockRejectedValueOnce(new Error('offline'))
    renderShop()
    await userEvent.click(await screen.findByRole('button', { name: 'Try again' }))
    expect(await screen.findByText(/no products found/i)).toBeInTheDocument()
  })
})
