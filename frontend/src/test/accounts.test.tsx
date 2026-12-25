import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ProtectedRoute from '../components/ProtectedRoute'
import { useAuth } from '../contexts/AuthContext'
import AccountPage from '../pages/AccountPage'
import ForgotPasswordPage from '../pages/ForgotPasswordPage'
import LoginPage from '../pages/LoginPage'
import RegisterPage from '../pages/RegisterPage'
import ResetPasswordPage from '../pages/ResetPasswordPage'
import * as api from '../services/api'
import { customer, refusal, renderApp } from './helpers'

vi.mock('../services/api')

/** What the browser and the login look like from outside the page. */
function Outside() {
  const { pathname, hash } = useLocation()
  const { user } = useAuth()
  return (
    <>
      <output>{pathname + hash}</output>
      <output>{user ? user.email : 'guest'}</output>
    </>
  )
}

const renderAt = (path: string) =>
  renderApp(
    <>
      <Outside />
      <Routes>
        <Route path="/" element={<p>Shop page</p>} />
        <Route path="/products" element={<p>Shop page</p>} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/account" element={<AccountPage />} />
        <Route element={<ProtectedRoute />}>
          <Route path="/orders" element={<p>Orders page</p>} />
        </Route>
      </Routes>
    </>,
    { path }
  )
const click = (name: string) => userEvent.click(screen.getByRole('button', { name }))

describe('accounts', () => {
  beforeEach(() => {
    vi.mocked(api.getCurrentUser).mockRejectedValue(refusal('Please log in', 401))
  })

  it('says why a login failed, then goes back to the page that asked for it', async () => {
    vi.mocked(api.login).mockRejectedValueOnce(refusal('Wrong email or password'))
    vi.mocked(api.login).mockResolvedValueOnce(customer)
    renderAt('/account')
    await userEvent.type(await screen.findByLabelText('Email'), 'jane@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'password123')
    await click('Log in')
    expect(await screen.findByRole('alert')).toHaveTextContent('Wrong email or password')
    expect(screen.getByRole('alert')).toHaveFocus()

    await click('Log in')
    expect(await screen.findByRole('heading', { name: 'Your account' })).toBeInTheDocument()
  })

  it('does not treat a visitor as logged out when the server is down', async () => {
    vi.mocked(api.getCurrentUser).mockRejectedValue(new Error('offline'))
    renderAt('/orders')
    expect(await screen.findByRole('button', { name: 'Try again' })).toBeInTheDocument()
    expect(screen.queryByLabelText('Email')).not.toBeInTheDocument()
  })

  it('registers and is logged in at once', async () => {
    vi.mocked(api.register).mockResolvedValue(customer)
    renderAt('/register')
    await userEvent.type(screen.getByLabelText('First name'), 'Jane')
    await userEvent.type(screen.getByLabelText('Last name'), 'Doe')
    await userEvent.type(screen.getByLabelText('Email'), 'jane@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'password123')
    await click('Create account')
    expect(await screen.findByText('Shop page')).toBeInTheDocument()
    expect(api.register).toHaveBeenCalledWith({
      first_name: 'Jane',
      last_name: 'Doe',
      email: 'jane@example.com',
      password: 'password123',
    })
  })

  it('never shortens a password that is too long without saying so', async () => {
    const problem = 'password: String should have at most 100 characters'
    vi.mocked(api.register).mockRejectedValue(refusal(problem, 422))
    renderAt('/register')
    await userEvent.type(screen.getByLabelText('First name'), 'Jane')
    await userEvent.type(screen.getByLabelText('Last name'), 'Doe')
    await userEvent.type(screen.getByLabelText('Email'), 'jane@example.com')
    await userEvent.click(screen.getByLabelText('Password'))
    await userEvent.paste('x'.repeat(120))
    expect(screen.getByLabelText('Password')).toHaveValue('x'.repeat(120))
    await click('Create account')
    expect(await screen.findByRole('alert')).toHaveTextContent(problem)
  })

  it('can show a password that is being typed', async () => {
    renderAt('/register')
    const password = screen.getByLabelText('Password')
    expect(password).toHaveAttribute('type', 'password')
    await click('Show password')
    expect(password).toHaveAttribute('type', 'text')
    await click('Hide password')
    expect(password).toHaveAttribute('type', 'password')
  })

  it('gives the same answer to everyone who forgot their password', async () => {
    renderAt('/forgot-password')
    await userEvent.type(screen.getByLabelText('Email'), 'nobody@example.com')
    await click('Send the link')
    expect(await screen.findByText(/^If nobody@example.com has an account/)).toHaveFocus()
  })

  it('resets the password with the token from the link, and takes it out of the address', async () => {
    renderAt('/reset-password#secret')
    await waitFor(() => expect(screen.getByText('/reset-password')).toBeInTheDocument())
    vi.mocked(api.resetPassword).mockRejectedValueOnce(refusal('This link has expired'))
    await userEvent.type(screen.getByLabelText('New password'), 'new-password')
    await click('Save')
    expect(await screen.findByRole('alert')).toHaveTextContent('This link has expired')
    expect(screen.getByRole('link', { name: 'Get a new link' })).toBeInTheDocument()

    await click('Save')
    expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
    expect(api.resetPassword).toHaveBeenLastCalledWith({
      token: 'secret',
      password: 'new-password',
    })
  })

  it('explains a reset link without its token', () => {
    renderAt('/reset-password')
    expect(screen.getByText(/this link is not complete/i)).toBeInTheDocument()
    expect(screen.queryByLabelText('New password')).not.toBeInTheDocument()
  })

  describe('the account page', () => {
    beforeEach(() => {
      vi.mocked(api.getCurrentUser).mockResolvedValue(customer)
      vi.mocked(api.logout).mockResolvedValue()
    })

    it('saves the name', async () => {
      vi.mocked(api.updateProfile).mockResolvedValue({ ...customer, first_name: 'Janet' })
      renderAt('/account')
      const name = await screen.findByLabelText('First name')
      await userEvent.clear(name)
      await userEvent.type(name, 'Janet')
      await click('Save name')
      expect(await screen.findByText('Name saved')).toBeInTheDocument()
      expect(api.updateProfile).toHaveBeenCalledWith({ first_name: 'Janet', last_name: 'Doe' })
    })

    it('keeps the password form open until the change worked', async () => {
      vi.mocked(api.changePassword).mockRejectedValueOnce(refusal('Your current password is wrong'))
      renderAt('/account')
      await userEvent.click(await screen.findByRole('button', { name: 'Change password' }))
      await userEvent.type(screen.getByLabelText('Current password'), 'old-password')
      await userEvent.type(screen.getByLabelText('New password'), 'new-password')
      await click('Save password')
      expect(await screen.findByRole('alert')).toHaveTextContent('Your current password is wrong')

      await click('Save password')
      expect(await screen.findByText('Password changed')).toBeInTheDocument()
      expect(screen.queryByLabelText('New password')).not.toBeInTheDocument()
      expect(api.changePassword).toHaveBeenLastCalledWith({
        current_password: 'old-password',
        new_password: 'new-password',
      })
    })

    it('goes to the shop after logging out, and stays when that failed', async () => {
      vi.mocked(api.logout).mockRejectedValueOnce(new Error('offline'))
      renderAt('/account')
      await userEvent.click(await screen.findByRole('button', { name: 'Log out' }))
      expect(await screen.findByRole('alert')).toHaveTextContent('Could not log you out')

      await click('Log out')
      expect(await screen.findByText('Shop page')).toBeInTheDocument()
      expect(await screen.findByText('guest')).toBeInTheDocument()
      expect(api.logout).toHaveBeenCalledTimes(2)
    })
  })
})
