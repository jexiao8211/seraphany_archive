import { Link, useSearchParams } from 'react-router-dom'

interface FilterTabsProps {
  label: string
  /** The name of this filter in the address. */
  name: string
  /** The first one is shown when the address names none. */
  tabs: Array<{ value: string; label: string; count?: number }>
}

/** Links that switch what a list shows. A search that is filled in stays. */
export default function FilterTabs({ label, name, tabs }: FilterTabsProps) {
  const [params] = useSearchParams()
  const current = tabs.find(({ value }) => value === params.get(name)) ?? tabs[0]

  const addressOf = (value: string) => {
    const next = new URLSearchParams(params)
    next.delete('page')
    if (value === tabs[0].value) next.delete(name)
    else next.set(name, value)
    return `?${next}`
  }

  return (
    <nav className="admin-tabs" aria-label={label}>
      {tabs.map((tab) => (
        <Link
          key={tab.value}
          to={addressOf(tab.value)}
          className="admin-nav-link"
          aria-current={tab === current ? 'page' : undefined}
        >
          {tab.label}
          {!!tab.count && <span className="admin-nav-count">{tab.count}</span>}
        </Link>
      ))}
    </nav>
  )
}
