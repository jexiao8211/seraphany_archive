import { act, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import SettingsPage from '../pages/admin/SettingsPage'
import * as api from '../services/api'
import type { ShippingRate } from '../types'
import { renderApp } from './helpers'

vi.mock('../services/api')

const standard: ShippingRate = {
  id: 1,
  name: 'Standard',
  countries: [],
  price: 0,
  free_over: null,
  min_days: null,
  max_days: null,
  is_active: true,
}

beforeEach(() => {
  vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('not logged in'))
  vi.mocked(api.getShippingRates).mockResolvedValue([standard])
  vi.mocked(api.getTaxRates).mockResolvedValue([])
  vi.mocked(api.getAllCountries).mockResolvedValue(['US', 'RE', 'FR'])
})

it('warns when no shipping rate is on', async () => {
  const { unmount } = renderApp(<SettingsPage />)
  await screen.findByText('Standard')
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  unmount()

  vi.mocked(api.getShippingRates).mockResolvedValue([{ ...standard, is_active: false }])
  renderApp(<SettingsPage />)
  expect(await screen.findByRole('alert')).toHaveTextContent('nobody can order')
})

it('never saves "only some countries" with none picked, which would mean everywhere', async () => {
  vi.mocked(api.saveShippingRate).mockResolvedValue(standard)
  renderApp(<SettingsPage />)
  await userEvent.click(await screen.findByRole('button', { name: 'Add shipping rate' }))
  await userEvent.type(screen.getByLabelText('Name'), 'Europe')
  await userEvent.type(screen.getByLabelText('Price ($)'), '12.50')
  await userEvent.click(screen.getByLabelText('Only some countries'))
  await userEvent.click(screen.getByRole('button', { name: 'Save' }))
  expect(screen.getByRole('alert')).toHaveTextContent('Choose at least one country')
  expect(api.saveShippingRate).not.toHaveBeenCalled()

  await userEvent.type(screen.getByRole('searchbox', { name: 'Search countries' }), 'reunion')
  await userEvent.click(screen.getByRole('checkbox', { name: 'Réunion' }))
  await userEvent.click(screen.getByRole('button', { name: 'Save' }))
  expect(api.saveShippingRate).toHaveBeenCalledWith(
    { ...standard, id: undefined, name: 'Europe', countries: ['RE'], price: 12.5 },
    undefined
  )
})

it('says so and closes the form when the rate was deleted by someone else', async () => {
  vi.mocked(api.saveShippingRate).mockRejectedValue(new Error('404'))
  renderApp(<SettingsPage />)
  await userEvent.click(await screen.findByRole('button', { name: 'Edit Standard' }))
  vi.mocked(api.getShippingRates).mockResolvedValue([])
  await userEvent.click(screen.getByRole('button', { name: 'Save' }))
  expect(await screen.findByRole('button', { name: 'Add shipping rate' })).toBeInTheDocument()
  expect(screen.getByText('Could not save the shipping rate.')).toBeInTheDocument()
})

it('lets no other form open while a rate is being saved', async () => {
  let finish: (saved: ShippingRate) => void = () => {}
  vi.mocked(api.getShippingRates).mockResolvedValue([
    standard,
    { ...standard, id: 2, name: 'Fast' },
  ])
  vi.mocked(api.saveShippingRate).mockReturnValue(new Promise((resolve) => (finish = resolve)))
  renderApp(<SettingsPage />)
  await userEvent.click(await screen.findByRole('button', { name: 'Edit Standard' }))
  await userEvent.click(screen.getByRole('button', { name: 'Save' }))
  expect(screen.getByRole('button', { name: 'Cancel' })).toBeDisabled()
  expect(screen.getByRole('button', { name: 'Edit Fast' })).toBeDisabled()

  await act(async () => finish(standard))
  expect(screen.getByRole('button', { name: 'Add shipping rate' })).toHaveFocus()
  await waitFor(() => expect(screen.getByRole('button', { name: 'Edit Fast' })).toBeEnabled())
})
