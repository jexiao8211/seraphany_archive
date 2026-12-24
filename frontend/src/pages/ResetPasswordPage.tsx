import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import AuthCard from '../components/AuthCard'
import { FormError } from '../components/FormMessage'
import PasswordField from '../components/PasswordField'
import { useAuth } from '../contexts/AuthContext'
import { useToast } from '../contexts/ToastContext'
import { useLinkToken } from '../hooks/useLinkToken'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { resetPassword } from '../services/api'

export default function ResetPasswordPage() {
  const { user, logout } = useAuth()
  const { showSuccess } = useToast()
  const navigate = useNavigate()
  const token = useLinkToken()
  const [password, setPassword] = useState('')

  const reset = useSingleMutation({
    mutationFn: async () => {
      await resetPassword({ token, password })
      // The reset ended every login of this account. Show that here too.
      if (user) await logout().catch(() => {})
    },
    onSuccess: () => {
      showSuccess('Password changed. You can log in now.')
      navigate('/login', { replace: true })
    },
  })

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    reset.mutate()
  }

  return (
    <AuthCard title="Choose a new password">
      {token ? (
        <>
          <FormError
            error={reset.error}
            fallback="Could not change your password. Please try again."
          />
          <form onSubmit={handleSubmit}>
            <PasswordField
              label="New password"
              name="password"
              isNew
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <button type="submit" disabled={reset.isPending} className="button primary block">
              {reset.isPending ? 'Saving...' : 'Save'}
            </button>
          </form>
        </>
      ) : (
        <p>This link is not complete. Open it from the email again, or ask for a new one.</p>
      )}
      <p className="auth-footer">
        <Link to="/forgot-password" className="auth-link">
          Get a new link
        </Link>
      </p>
    </AuthCard>
  )
}
