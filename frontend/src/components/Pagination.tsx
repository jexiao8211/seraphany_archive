interface PaginationProps {
  page: number
  limit: number
  total: number
  onChange: (page: number) => void
}

/** Previous and Next under a list, or a way back when the list has fewer pages than that. */
export default function Pagination({ page, limit, total, onChange }: PaginationProps) {
  const pages = Math.max(1, Math.ceil(total / limit))
  if (page > pages) {
    return (
      <div className="empty-state">
        <p>There is no page {page}.</p>
        <button className="button primary" onClick={() => onChange(1)}>
          Back to page 1
        </button>
      </div>
    )
  }
  if (pages === 1) return null
  return (
    <nav className="pagination" aria-label="Pages">
      <button
        className="button secondary small"
        onClick={() => onChange(page - 1)}
        disabled={page <= 1}
      >
        Previous
      </button>
      <span>
        Page {page} of {pages}
      </span>
      <button
        className="button secondary small"
        onClick={() => onChange(page + 1)}
        disabled={page >= pages}
      >
        Next
      </button>
    </nav>
  )
}
