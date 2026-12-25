import type { ReactNode } from 'react'

interface ErrorStateProps {
  title: string
  message: string
  /** What the visitor can do next, such as a link back. */
  children?: ReactNode
}

export default function ErrorState({ title, message, children }: ErrorStateProps) {
  return (
    <div className="error-container">
      <h2>{title}</h2>
      <p>{message}</p>
      {children}
    </div>
  )
}
