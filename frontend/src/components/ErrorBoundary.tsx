import { Component } from 'react'
import type { ReactNode } from 'react'
import { useLocation } from 'react-router-dom'
import ErrorState from './ErrorState'

interface BoundaryProps {
  pathname: string
  children: ReactNode
}

// React can only catch what a page throws in a class.
class Boundary extends Component<BoundaryProps, { hasFailed: boolean }> {
  state = { hasFailed: false }

  static getDerivedStateFromError() {
    return { hasFailed: true }
  }

  // Another page may work, so leaving the broken one is enough to try again.
  componentDidUpdate(previous: BoundaryProps, { hasFailed }: { hasFailed: boolean }) {
    if (hasFailed && previous.pathname !== this.props.pathname) this.setState({ hasFailed: false })
  }

  render() {
    if (!this.state.hasFailed) return this.props.children
    return (
      <ErrorState title="Could not open this page" message="Reloading it usually helps.">
        <button className="button primary" onClick={() => window.location.reload()}>
          Reload the page
        </button>
      </ErrorState>
    )
  }
}

/** Shows a message in place of a page that breaks, or whose script can't be downloaded. */
export default function ErrorBoundary({ children }: { children: ReactNode }) {
  return <Boundary pathname={useLocation().pathname}>{children}</Boundary>
}
