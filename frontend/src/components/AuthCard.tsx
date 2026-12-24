import type { ReactNode } from 'react'
import PageTitle from './PageTitle'

/** The layout of the small single-form pages: login, register, passwords and unsubscribe. */
export default function AuthCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="auth-page">
      <PageTitle>{title}</PageTitle>
      <div className="auth-card">
        <h1 className="auth-title">{title}</h1>
        {children}
      </div>
    </div>
  )
}
