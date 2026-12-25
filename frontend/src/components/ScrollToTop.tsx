import { useEffect } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'

/** Starts each newly opened page at the top. Back and Forward keep their scroll position. */
export default function ScrollToTop() {
  const { pathname } = useLocation()
  const navigationType = useNavigationType()

  useEffect(() => {
    if (navigationType !== 'POP') window.scrollTo(0, 0)
  }, [pathname, navigationType])

  return null
}
