import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Header from '../components/Header'
import * as api from '../services/api'
import { customer, makeProduct, renderApp } from './helpers'

vi.mock('../services/api')

const desktopNav = () => screen.getByRole('navigation', { name: 'Main' })

describe('Header', () => {
  beforeEach(() => {
    vi.mocked(api.getProducts).mockResolvedValue([makeProduct()])
  })

  it('offers guests a login and hides the account links', () => {
    renderApp(<Header />)
    expect(screen.getAllByRole('link', { name: 'Log in' })[0]).toHaveAttribute('href', '/login')
    expect(desktopNav()).not.toHaveTextContent('Orders')
    expect(desktopNav()).not.toHaveTextContent('Admin')
  })

  it('shows Orders to customers and Admin only to admins', async () => {
    localStorage.setItem('auth_token', 'token')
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
    await userEvent.click(screen.getAllByRole('button', { name: 'Search' })[0])
    await userEvent.type(screen.getByRole('textbox', { name: 'Search products' }), 'silk')

    expect(await screen.findByText('Silk Dress')).toBeInTheDocument()
    expect(api.getProducts).toHaveBeenCalledTimes(1)
    expect(api.getProducts).toHaveBeenCalledWith({ search: 'silk', limit: 8 })
  })
})
