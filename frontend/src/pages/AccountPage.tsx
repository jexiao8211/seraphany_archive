import { useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { TextField } from '../components/FormField'
import { FormError } from '../components/FormMessage'
import PageTitle from '../components/PageTitle'
import PasswordField from '../components/PasswordField'
import ProtectedRoute from '../components/ProtectedRoute'
import { useAuth } from '../contexts/AuthContext'
import { useToast } from '../contexts/ToastContext'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { changePassword } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { User } from '../types'

export default function AccountPage() {
  const { user, isLoading, logout } = useAuth()
  const logOut = useSingleMutation({ mutationFn: logout })

  // This page is not inside ProtectedRoute, which would answer logging out with the login page.
  if (!user && !logOut.isIdle) return <Navigate to="/" replace />
  if (isLoading || !user) return <ProtectedRoute />

  return (
    <div className="page account-page">
      <PageTitle>Your account</PageTitle>
      <div className="page-header">
        <h1>Your account</h1>
        <Link to="/orders" className="button secondary">
          Your orders
        </Link>
      </div>
      <NameForm user={user} />
      <PasswordSection email={user.email} />
      <section className="account-section">
        <FormError error={logOut.error} fallback="Could not log you out. Please try again." />
        <button
          className="button secondary"
          onClick={() => logOut.mutate()}
          disabled={logOut.isPending}
        >
          Log out
        </button>
      </section>
    </div>
  )
}

function NameForm({ user }: { user: User }) {
  const { updateProfile } = useAuth()
  const { showSuccess } = useToast()
  const queryClient = useQueryClient()
  const [firstName, setFirstName] = useState(user.first_name)
  const [lastName, setLastName] = useState(user.last_name)

  const save = useSingleMutation({
    mutationFn: () => updateProfile({ first_name: firstName, last_name: lastName }),
    onSuccess: () => {
      showSuccess('Name saved')
      return queryClient.invalidateQueries({ queryKey: queryKeys.admin.all })
    },
  })

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    save.mutate()
  }

  return (
    <form onSubmit={handleSubmit}>
      <p>{user.email}</p>
      <div className="form-row">
        <TextField
          label="First name"
          name="first_name"
          autoComplete="given-name"
          maxLength={100}
          value={firstName}
          onChange={(event) => setFirstName(event.target.value)}
          required
        />
        <TextField
          label="Last name"
          name="last_name"
          autoComplete="family-name"
          maxLength={100}
          value={lastName}
          onChange={(event) => setLastName(event.target.value)}
          required
        />
      </div>
      <FormError error={save.error} fallback="Could not save your name. Please try again." />
      <button type="submit" disabled={save.isPending} className="button primary">
        {save.isPending ? 'Saving...' : 'Save name'}
      </button>
    </form>
  )
}

function PasswordSection({ email }: { email: string }) {
  const { showSuccess } = useToast()
  const toggleRef = useRef<HTMLButtonElement>(null)
  const [isOpen, setIsOpen] = useState(false)

  const handleSaved = () => {
    setIsOpen(false)
    toggleRef.current?.focus()
    showSuccess('Password changed')
  }

  return (
    <section className="account-section">
      <button
        ref={toggleRef}
        className="button secondary"
        onClick={() => setIsOpen(!isOpen)}
        aria-expanded={isOpen}
      >
        Change password
      </button>
      {isOpen && <PasswordForm email={email} onSaved={handleSaved} />}
    </section>
  )
}

function PasswordForm({ email, onSaved }: { email: string; onSaved: () => void }) {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const save = useSingleMutation({
    mutationFn: () => changePassword({ current_password: current, new_password: next }),
    onSuccess: onSaved,
  })

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    save.mutate()
  }

  return (
    <form onSubmit={handleSubmit} className="account-password">
      {/* Tells password managers which account this is. */}
      <input type="email" autoComplete="username" value={email} readOnly hidden />
      <PasswordField
        label="Current password"
        name="current_password"
        value={current}
        onChange={(event) => setCurrent(event.target.value)}
      />
      <PasswordField
        label="New password"
        name="new_password"
        isNew
        value={next}
        onChange={(event) => setNext(event.target.value)}
      />
      <p className="form-hint">This logs you out everywhere else.</p>
      <FormError error={save.error} fallback="Could not change your password. Please try again." />
      <button type="submit" disabled={save.isPending} className="button primary">
        {save.isPending ? 'Saving...' : 'Save password'}
      </button>
    </form>
  )
}
