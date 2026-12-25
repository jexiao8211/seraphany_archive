import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import App from '../App'
import * as api from '../services/api'
import { customer, makePage } from './helpers'

vi.mock('../services/api')
// What a browser gets for an old file once a new version of the site is out.
vi.mock('../pages/admin/UsersPage', () => {
  throw new Error('Failed to fetch dynamically imported module')
})

afterEach(() => window.history.replaceState(null, '', '/'))

it('keeps the header when a page can’t be downloaded, and Back still works', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  vi.stubGlobal('scrollTo', vi.fn())
  vi.mocked(api.getCurrentUser).mockResolvedValue({ ...customer, is_admin: true })
  vi.mocked(api.getAdminOrders).mockResolvedValue(makePage([]))
  window.history.replaceState(null, '', '/admin/orders')
  render(<App />)
  await userEvent.click(await screen.findByRole('link', { name: 'Users' }))

  expect(await screen.findByText('Could not open this page')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Reload the page' })).toBeInTheDocument()
  expect(screen.getAllByRole('link', { name: 'Your account' }).length).toBeGreaterThan(0)

  act(() => window.history.back())
  expect(await screen.findByRole('heading', { name: 'Orders' })).toBeInTheDocument()
})
