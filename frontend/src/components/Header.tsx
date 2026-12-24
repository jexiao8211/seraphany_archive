import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'
import { useCart } from '../contexts/CartContext'
import { BagIcon, SearchIcon, UserIcon } from './icons'
import SearchBox from './SearchBox'

const NAV_LINKS = [
  { to: '/products', label: 'Shop' },
  { to: '/rentals', label: 'Rentals' },
  { to: '/appointments', label: 'Showroom' },
  { to: '/about', label: 'About' },
]

export default function Header() {
  const { user } = useAuth()
  const { itemCount } = useCart()
  const location = useLocation()
  const headerRef = useRef<HTMLElement>(null)
  const [openPanel, setOpenPanel] = useState<'menu' | 'search' | null>(null)

  const closePanel = () => setOpenPanel(null)
  const togglePanel = (panel: 'menu' | 'search') =>
    setOpenPanel((current) => (current === panel ? null : panel))

  useEffect(closePanel, [location])

  // Closing without choosing anything goes back to the button that opened the panel. There are two
  // search buttons, one of them hidden, and a hidden one ignores this.
  const dismissPanel = () => {
    headerRef.current
      ?.querySelectorAll<HTMLElement>('[aria-expanded="true"]')
      .forEach((button) => button.focus())
    closePanel()
  }

  useEffect(() => {
    const handleMouseDown = (event: MouseEvent) => {
      if (!headerRef.current?.contains(event.target as Node)) closePanel()
    }
    document.addEventListener('mousedown', handleMouseDown)
    return () => document.removeEventListener('mousedown', handleMouseDown)
  }, [])

  // Logging out is on the account page.
  const account = user
    ? { to: '/account', label: 'Your account' }
    : { to: '/login', label: 'Log in' }
  const accountLinks = [
    ...(user ? [{ to: '/orders', label: 'Orders' }] : []),
    ...(user?.is_admin ? [{ to: '/admin', label: 'Admin' }] : []),
  ]

  const renderSearchButton = (className: string) => (
    <button
      className={`header-icon-btn ${className}`}
      onClick={() => togglePanel('search')}
      aria-label="Search"
      aria-expanded={openPanel === 'search'}
    >
      <SearchIcon />
    </button>
  )

  return (
    <header
      className="header"
      ref={headerRef}
      onKeyDown={(event) => event.key === 'Escape' && dismissPanel()}
    >
      <div className="header-main">
        <div className="header-container">
          <button
            className="header-mobile-menu-btn"
            onClick={() => togglePanel('menu')}
            aria-label="Menu"
            aria-expanded={openPanel === 'menu'}
          >
            <span className={`hamburger ${openPanel === 'menu' ? 'open' : ''}`}>
              <span />
              <span />
              <span />
            </span>
          </button>

          <div className="header-left">{renderSearchButton('')}</div>

          <Link to="/" className="header-logo">
            <img src="/logo.png" alt="Seraphany Archive" className="header-logo-image" />
          </Link>

          <div className="header-right">
            {renderSearchButton('header-mobile-search')}
            <Link
              to={account.to}
              className="header-icon-btn header-desktop-only"
              aria-label={account.label}
              title={account.label}
            >
              <UserIcon />
            </Link>
            <Link to="/cart" className="header-icon-btn header-cart-btn" aria-label="Cart">
              <BagIcon />
              {itemCount > 0 && <span className="header-cart-badge">{itemCount}</span>}
            </Link>
          </div>
        </div>

        {openPanel === 'search' && <SearchBox onNavigate={closePanel} onDismiss={dismissPanel} />}
      </div>

      <nav className="header-nav-desktop" aria-label="Main">
        {[...NAV_LINKS, ...accountLinks].map(({ to, label }) => (
          <Link key={to} to={to} className="header-nav-link">
            {label}
          </Link>
        ))}
      </nav>

      <nav
        className={`header-mobile-menu ${openPanel === 'menu' ? 'open' : ''}`}
        aria-label="Mobile"
      >
        {NAV_LINKS.map(({ to, label }) => (
          <Link key={to} to={to} className="mobile-menu-link">
            {label}
          </Link>
        ))}
        <div className="mobile-menu-divider" />
        {accountLinks.map(({ to, label }) => (
          <Link key={to} to={to} className="mobile-menu-link">
            {label}
          </Link>
        ))}
        <Link to={account.to} className="mobile-menu-link">
          {account.label}
        </Link>
      </nav>
      {openPanel === 'menu' && <div className="header-overlay" onClick={closePanel} />}
    </header>
  )
}
