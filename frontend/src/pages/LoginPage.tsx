import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import AuthCard from '../components/AuthCard'
import { TextField } from '../components/FormField'
import { FormError } from '../components/FormMessage'
import PasswordField from '../components/PasswordField'
import { useAuth } from '../contexts/AuthContext'
import { useReturnPath } from '../hooks/useReturnPath'
import { useSingleMutation } from '../hooks/useSingleMutation'

export default function LoginPage() {
  const { user, login } = useAuth()
  const returnPath = useReturnPath()
  const { state } = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const logIn = useSingleMutation({ mutationFn: () => login(email, password) })

  if (user) return <Navigate to={returnPath} replace />

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    logIn.mutate()
  }

  return (
    <AuthCard title="Log in">
      <FormError error={logIn.error} fallback="Could not log in. Please try again." />
      <form onSubmit={handleSubmit}>
        <TextField
          label="Email"
          name="email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
        />
        <PasswordField
          label="Password"
          name="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <button type="submit" disabled={logIn.isPending} className="button primary block">
          {logIn.isPending ? 'Logging in...' : 'Log in'}
        </button>
      </form>
      <p className="auth-footer">
        <Link to="/forgot-password" state={{ ...state, email }} className="auth-link">
          Forgot your password?
        </Link>
      </p>
      <p className="auth-footer">
        New here?{' '}
        <Link to="/register" state={state} className="auth-link">
          Create an account
        </Link>
      </p>
    </AuthCard>
  )
}
