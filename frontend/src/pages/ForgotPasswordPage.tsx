import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation } from 'react-router-dom'
import AuthCard from '../components/AuthCard'
import { TextField } from '../components/FormField'
import { FormError, FormSuccess } from '../components/FormMessage'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { requestPasswordReset } from '../services/api'

export default function ForgotPasswordPage() {
  const { state } = useLocation()
  const [email, setEmail] = useState<string>(state?.email ?? '') // as typed on the login page
  const request = useSingleMutation({ mutationFn: () => requestPasswordReset(email) })

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    request.mutate()
  }

  return (
    <AuthCard title="Forgot your password?">
      {request.isSuccess ? (
        // Says the same whether or not there is an account, so nobody can use it to find out.
        <FormSuccess>
          If {email} has an account, we've sent it a link to choose a new password. It works for one
          hour. Nothing there? Look in your spam folder.
        </FormSuccess>
      ) : (
        <>
          <FormError error={request.error} fallback="Could not send the link. Please try again." />
          <form onSubmit={handleSubmit}>
            <TextField
              label="Email"
              name="email"
              type="email"
              autoComplete="username"
              hint="We'll send you a link to choose a new one."
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
            <button type="submit" disabled={request.isPending} className="button primary block">
              {request.isPending ? 'Sending...' : 'Send the link'}
            </button>
          </form>
        </>
      )}
      <p className="auth-footer">
        <Link to="/login" state={state} className="auth-link">
          Back to log in
        </Link>
      </p>
    </AuthCard>
  )
}
