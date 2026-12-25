import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

/**
 * The secret at the end of a link from an email (/page#secret). It is taken out of the address bar
 * at once, so that it does not stay in the browser's history or in a copied address.
 */
export function useLinkToken(): string {
  const { hash, pathname } = useLocation()
  const navigate = useNavigate()
  const [token, setToken] = useState(hash.slice(1))

  useEffect(() => {
    if (!hash) return
    setToken(hash.slice(1)) // a second link can be opened while the page is still there
    navigate(pathname, { replace: true })
  }, [hash, pathname, navigate])

  return token
}
