import type { ReactNode } from 'react'
import PageTitle from '../PageTitle'

interface AdminPageProps {
  title: string
  /** Shown under the title. */
  subtitle?: ReactNode
  /** Links and buttons beside the title. */
  actions?: ReactNode
  children: ReactNode
}

/** The frame of every admin page: browser title, heading and page-wide actions. */
export default function AdminPage({ title, subtitle, actions, children }: AdminPageProps) {
  return (
    <div className="page">
      <PageTitle>{title}</PageTitle>
      <div className="page-header">
        <div>
          <h1>{title}</h1>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {actions && <div className="admin-page-actions">{actions}</div>}
      </div>
      {children}
    </div>
  )
}
