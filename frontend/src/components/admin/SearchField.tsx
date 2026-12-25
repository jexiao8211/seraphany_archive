import { useEffect, useRef, useState } from 'react'

const DELAY_MS = 300

interface SearchFieldProps {
  label: string
  value: string
  onSearch: (text: string) => void
}

/** A search input that reports what was typed once the typing pauses. */
export default function SearchField({ label, value, onSearch }: SearchFieldProps) {
  const [text, setText] = useState(value)
  const reported = useRef(value)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  // The page may change its other filters before the timer ends. An older onSearch would undo that.
  const latestOnSearch = useRef(onSearch)
  useEffect(() => {
    latestOnSearch.current = onSearch
  }, [onSearch])

  // Follows the browser's Back button, but never undoes what is being typed.
  useEffect(() => {
    if (value === reported.current) return
    reported.current = value
    setText(value)
  }, [value])

  useEffect(() => () => clearTimeout(timer.current), [])

  const handleChange = (typed: string) => {
    setText(typed)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => {
      reported.current = typed.trim()
      latestOnSearch.current(typed.trim())
    }, DELAY_MS)
  }

  return (
    <input
      type="search"
      placeholder={label}
      aria-label={label}
      maxLength={200}
      value={text}
      onChange={(event) => handleChange(event.target.value)}
      className="form-input admin-search"
    />
  )
}
