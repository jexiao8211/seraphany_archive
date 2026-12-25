import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { subscribe } from '../services/api'
import { onSubmit } from '../utils/forms'
import { FormError, FormSuccess } from './FormMessage'

const LINKS = [
  { to: '/contact', label: 'Contact' },
  { to: '/rentals', label: 'Rentals' },
  { to: '/appointments', label: 'Showroom' },
  { to: '/about', label: 'About' },
]

export default function Footer() {
  const [email, setEmail] = useState('')
  const signUp = useSingleMutation({ mutationFn: () => subscribe(email) })

  return (
    <footer className="footer">
      <div className="footer-container">
        <div className="footer-newsletter">
          {signUp.isSuccess ? (
            <FormSuccess>You're on the list. Thank you!</FormSuccess>
          ) : (
            <form onSubmit={onSubmit(() => signUp.mutate())}>
              <label htmlFor="newsletter-email">Subscribe to our newsletter</label>
              <div className="footer-newsletter-row">
                <input
                  id="newsletter-email"
                  type="email"
                  placeholder="Email"
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  className="footer-newsletter-input"
                  required
                />
                <button
                  type="submit"
                  disabled={signUp.isPending}
                  className="footer-newsletter-button"
                >
                  Subscribe
                </button>
              </div>
              <FormError error={signUp.error} fallback="Could not sign you up. Please try again." />
            </form>
          )}
        </div>
        <nav className="footer-links" aria-label="Footer">
          {LINKS.map(({ to, label }) => (
            <Link key={to} to={to} className="footer-link">
              {label}
            </Link>
          ))}
        </nav>
        <p className="footer-copyright">&copy; {new Date().getFullYear()}, Seraphany Archive</p>
      </div>
    </footer>
  )
}
