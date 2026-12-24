import { useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import AuthCard from '../components/AuthCard'
import { TextField } from '../components/FormField'
import { FormError } from '../components/FormMessage'
import PasswordField from '../components/PasswordField'
import { useAuth } from '../contexts/AuthContext'
import { useReturnPath } from '../hooks/useReturnPath'
import { useSingleMutation } from '../hooks/useSingleMutation'

export default function RegisterPage() {
  const { user, register } = useAuth()
  const returnPath = useReturnPath()
  const { state } = useLocation()
  const [values, setValues] = useState({ first_name: '', last_name: '', email: '', password: '' })
  const signUp = useSingleMutation({ mutationFn: () => register(values) })

  if (user) return <Navigate to={returnPath} replace />

  const fieldProps = (name: keyof typeof values) => ({
    name,
    value: values[name],
    onChange: (event: ChangeEvent<HTMLInputElement>) =>
      setValues({ ...values, [name]: event.target.value }),
    required: true,
  })

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    signUp.mutate()
  }

  return (
    <AuthCard title="Create an account">
      <FormError error={signUp.error} fallback="Could not create your account. Please try again." />
      <form onSubmit={handleSubmit}>
        <div className="form-row">
          <TextField
            label="First name"
            autoComplete="given-name"
            maxLength={100}
            {...fieldProps('first_name')}
          />
          <TextField
            label="Last name"
            autoComplete="family-name"
            maxLength={100}
            {...fieldProps('last_name')}
          />
        </div>
        <TextField label="Email" type="email" autoComplete="username" {...fieldProps('email')} />
        <PasswordField label="Password" isNew {...fieldProps('password')} />
        <button type="submit" disabled={signUp.isPending} className="button primary block">
          {signUp.isPending ? 'Creating account...' : 'Create account'}
        </button>
      </form>
      <p className="auth-footer">
        Already have an account?{' '}
        <Link to="/login" state={state} className="auth-link">
          Log in
        </Link>
      </p>
    </AuthCard>
  )
}
