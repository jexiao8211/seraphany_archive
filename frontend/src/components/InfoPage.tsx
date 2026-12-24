import type { ReactNode } from 'react'
import PageTitle from './PageTitle'

/** The layout shared by the plain pages: About, Rentals, Showroom and Contact. */
export function InfoPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <article className="info-page">
      <PageTitle>{title}</PageTitle>
      <h1>{title}</h1>
      {children}
    </article>
  )
}

/** A row of short titled points. */
export function InfoPoints({ points }: { points: Array<{ title: string; text: string }> }) {
  return (
    <div className="info-points">
      {points.map(({ title, text }) => (
        <div key={title}>
          <h3>{title}</h3>
          <p>{text}</p>
        </div>
      ))}
    </div>
  )
}
