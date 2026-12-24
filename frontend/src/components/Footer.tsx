import { useState } from 'react'
import type { FormEvent } from 'react'

export default function Footer() {
  const [email, setEmail] = useState('')

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    // TODO: there is no newsletter service yet, so the address is not saved anywhere.
    setEmail('')
  }

  return (
    <footer className="footer">
      <div className="footer-container">
        <form onSubmit={handleSubmit} className="footer-newsletter">
          <label htmlFor="newsletter-email">Subscribe to our newsletter</label>
          <div className="footer-newsletter-row">
            <input
              id="newsletter-email"
              type="email"
              placeholder="Email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="footer-newsletter-input"
              required
            />
            <button type="submit" className="footer-newsletter-button">
              Subscribe
            </button>
          </div>
        </form>
        <p className="footer-copyright">&copy; {new Date().getFullYear()}, Seraphany Archive</p>
      </div>
    </footer>
  )
}
