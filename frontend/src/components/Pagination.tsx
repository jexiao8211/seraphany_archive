interface PaginationProps {
  page: number
  limit: number
  total: number
  onChange: (page: number) => void
}

/** Previous and Next under a list. Shows nothing when everything fits on one page. */
export default function Pagination({ page, limit, total, onChange }: PaginationProps) {
  const pages = Math.ceil(total / limit)
  if (pages <= 1 && page === 1) return null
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
        Page {page} of {Math.max(pages, 1)}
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
