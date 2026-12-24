import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Header from '../components/Header'
import * as api from '../services/api'
import { customer, makePage, makeProduct, renderApp } from './helpers'

vi.mock('../services/api')

const desktopNav = () => screen.getByRole('navigation', { name: 'Main' })
const openSearch = async () => {
  await userEvent.click(screen.getAllByRole('button', { name: 'Search' })[0])
  return screen.getByRole('textbox', { name: 'Search products' })
}

describe('Header', () => {
  beforeEach(() => {
    vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('guest'))
    vi.mocked(api.getProducts).mockResolvedValue(makePage([makeProduct()]))
  })

  it('offers guests a login and hides the account links', () => {
    renderApp(<Header />)
    expect(screen.getAllByRole('link', { name: 'Log in' })[0]).toHaveAttribute('href', '/login')
    expect(desktopNav()).not.toHaveTextContent('Orders')
    expect(desktopNav()).not.toHaveTextContent('Admin')
  })

  it('shows Orders to customers and Admin only to admins', async () => {
    vi.mocked(api.getCurrentUser).mockResolvedValue(customer)
    const { unmount } = renderApp(<Header />)
    await waitFor(() => expect(desktopNav()).toHaveTextContent('Orders'))
    expect(desktopNav()).not.toHaveTextContent('Admin')
    unmount()

    vi.mocked(api.getCurrentUser).mockResolvedValue({ ...customer, is_admin: true })
    renderApp(<Header />)
    await waitFor(() => expect(desktopNav()).toHaveTextContent('Admin'))
  })

  it('counts the items in the cart', () => {
    localStorage.setItem(
      'seraphany_cart',
      JSON.stringify([{ id: 1, name: 'Silk Dress', price: 120, quantity: 3, image: '' }])
    )
    renderApp(<Header />)
    expect(screen.getByRole('link', { name: 'Cart' })).toHaveTextContent('3')
  })

  it('searches once typing stops, not once per letter', async () => {
    renderApp(<Header />)
    await userEvent.type(await openSearch(), 'silk')

    expect(await screen.findByText('Silk Dress')).toBeInTheDocument()
    expect(api.getProducts).toHaveBeenCalledTimes(1)
    expect(api.getProducts).toHaveBeenCalledWith({ search: 'silk', limit: 8 })
  })

  it('offers all results only when there are more than fit', async () => {
    vi.mocked(api.getProducts).mockResolvedValue(makePage([makeProduct()], 20))
    renderApp(<Header />)
    await userEvent.type(await openSearch(), 'silk')
    expect(await screen.findByRole('link', { name: 'View all 20 results' })).toHaveAttribute(
      'href',
      '/products?search=silk'
    )
  })

  it('lets the arrow keys reach the results, and Escape go back to the button', async () => {
    renderApp(<Header />)
    const input = await openSearch()
    await userEvent.type(input, 'silk')
    const result = await screen.findByRole('link', { name: /silk dress/i })

    await userEvent.keyboard('{ArrowDown}')
    expect(result).toHaveFocus()
    await userEvent.keyboard('{ArrowUp}')
    expect(input).toHaveFocus()

    await userEvent.keyboard('{Escape}')
    expect(input).not.toBeInTheDocument()
    expect(document.activeElement).toHaveAccessibleName('Search')
  })
})
