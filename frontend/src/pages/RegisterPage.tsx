import { useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { TextField } from '../components/FormField'
import { MIN_PASSWORD_LENGTH } from '../config/constants'
import { useAuth } from '../contexts/AuthContext'
import { useReturnPath } from '../hooks/useReturnPath'
import { getErrorMessage } from '../utils/errors'

export default function RegisterPage() {
  const { user, register } = useAuth()
  const returnPath = useReturnPath()
  const location = useLocation()
  const [values, setValues] = useState({
    first_name: '',
    last_name: '',
    email: '',
    password: '',
    confirmPassword: '',
  })
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  if (user) return <Navigate to={returnPath} replace />

  const fieldProps = (name: keyof typeof values) => ({
    name,
    value: values[name],
    onChange: (event: ChangeEvent<HTMLInputElement>) =>
      setValues({ ...values, [name]: event.target.value }),
    required: true,
  })

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    const { confirmPassword, ...newUser } = values
    if (newUser.password !== confirmPassword) {
      setError('Passwords do not match')
      return
    }
    if (newUser.password.length < MIN_PASSWORD_LENGTH) {
      setError(`Password must be at least ${MIN_PASSWORD_LENGTH} characters long`)
      return
    }

    setError('')
    setIsSubmitting(true)
    try {
      await register(newUser)
    } catch (err) {
      setError(getErrorMessage(err, 'Registration failed. Please try again.'))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1 className="auth-title">Create Your Account</h1>
        {error && (
          <div className="auth-error" role="alert">
            {error}
          </div>
        )}
        <form onSubmit={handleSubmit}>
          <div className="form-row">
            <TextField
              label="First Name"
              autoComplete="given-name"
              placeholder="Jane"
              {...fieldProps('first_name')}
            />
            <TextField
              label="Last Name"
              autoComplete="family-name"
              placeholder="Doe"
              {...fieldProps('last_name')}
            />
          </div>
          <TextField
            label="Email"
            type="email"
            autoComplete="email"
            placeholder="your.email@example.com"
            {...fieldProps('email')}
          />
          <TextField
            label="Password"
            type="password"
            autoComplete="new-password"
            hint={`Must be at least ${MIN_PASSWORD_LENGTH} characters`}
            {...fieldProps('password')}
          />
          <TextField
            label="Confirm Password"
            type="password"
            autoComplete="new-password"
            {...fieldProps('confirmPassword')}
          />
          <button type="submit" disabled={isSubmitting} className="button primary block">
            {isSubmitting ? 'Creating account...' : 'Create Account'}
          </button>
        </form>
        <p className="auth-footer">
          Already have an account?{' '}
          <Link to="/login" state={location.state} className="auth-link">
            Login here
          </Link>
        </p>
      </div>
    </div>
  )
}
