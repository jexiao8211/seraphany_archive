import { useRef, useState } from 'react'
import { getCountryName } from '../../utils/format'
import { useCountries } from './useCountries'

/** Without accents, so that "turkiye" finds Türkiye. */
const simplify = (text: string) =>
  text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()

interface CountryPickerProps {
  picked: string[]
  onChange: (codes: string[]) => void
  error?: string
}

/** Tick any number of countries in a list that a search box shortens. */
export default function CountryPicker({ picked, onChange, error }: CountryPickerProps) {
  const countries = useCountries()
  const [search, setSearch] = useState('')
  const inputRef = useRef<HTMLInputElement>(null)
  const matches = countries.filter(({ name }) => simplify(name).includes(simplify(search.trim())))

  const remove = (code: string) => onChange(picked.filter((other) => other !== code))

  return (
    <fieldset className="country-picker">
      <legend className="visually-hidden">Countries</legend>
      {picked.length > 0 && (
        <ul className="country-picked">
          {picked.map((code) => (
            <li key={code}>
              <button
                type="button"
                className="badge"
                onClick={() => {
                  remove(code)
                  inputRef.current?.focus()
                }}
                aria-label={`Remove ${getCountryName(code)}`}
              >
                {getCountryName(code)} ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <input
        ref={inputRef}
        id="countries"
        type="search"
        placeholder="Search countries"
        aria-label="Search countries"
        aria-invalid={!!error}
        aria-describedby={error && 'countries-error'}
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        onKeyDown={(event) => event.key === 'Enter' && event.preventDefault()} // don't submit the form
        className="form-input"
      />
      <div className="country-options">
        {matches.map(({ code, name }) => (
          <label key={code} className="admin-check">
            <input
              type="checkbox"
              checked={picked.includes(code)}
              onChange={(event) =>
                event.target.checked ? onChange([...picked, code]) : remove(code)
              }
            />
            {name}
          </label>
        ))}
        {matches.length === 0 && <p className="form-hint">No country matches</p>}
      </div>
      {error && (
        <span id="countries-error" className="form-error" role="alert">
          {error}
        </span>
      )}
    </fieldset>
  )
}
