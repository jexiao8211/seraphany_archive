import type { ReactNode } from 'react'

/** The layout shared by the text-only pages: About, Rentals and Showroom. */
export function InfoPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <article className="info-page">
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
