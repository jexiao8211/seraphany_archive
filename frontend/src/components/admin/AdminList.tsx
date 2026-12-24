import type { UseQueryResult } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import type { Page } from '../../types'
import Loading from '../Loading'
import Pagination from '../Pagination'
import RetryError from '../RetryError'

interface AdminListProps<T> {
  query: UseQueryResult<Page<T>>
  /** What is listed, such as "orders". */
  items: string
  emptyMessage: string
  onPageChange: (page: number) => void
  children: (items: T[]) => ReactNode
}

/** One page of an admin list, or what to show while it is loading, broken or empty. */
export default function AdminList<T>({
  query,
  items,
  emptyMessage,
  onPageChange,
  children,
}: AdminListProps<T>) {
  const { data, error, isPlaceholderData } = query
  const listRef = useRef<HTMLDivElement>(null)
  const hasFocus = useRef(false)

  // When a used button leaves with its row, the keyboard stays in the list instead of starting
  // again at the top of the page.
  useEffect(() => {
    if (hasFocus.current && document.activeElement === document.body) {
      listRef.current?.focus({ preventScroll: true })
    }
  }, [data])

  if (!data) {
    if (!error) return <Loading message={`Loading ${items}...`} />
    return <RetryError title={`Could not load ${items}`} query={query} />
  }
  return (
    // Old results stay in place, faded, while new ones load.
    <div
      className="admin-list"
      ref={listRef}
      tabIndex={-1}
      onFocus={() => (hasFocus.current = true)}
      onBlur={({ relatedTarget }) => {
        // Nothing else takes the focus when a question pops up or the button is switched off.
        if (relatedTarget) hasFocus.current = false
      }}
      aria-busy={isPlaceholderData}
    >
      {data.items.length > 0 && children(data.items)}
      {data.total === 0 && <p className="empty-state">{emptyMessage}</p>}
      <Pagination {...data} onChange={onPageChange} />
    </div>
  )
}
