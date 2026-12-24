import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import type { ShippingRate, ShippingRateData } from '../../types'
import { TextField } from '../FormField'
import CountryPicker from './CountryPicker'
import { focusFirst, isPrice, isWholeNumber, readForm, toNumberOrNull } from './fields'

const MAX_DAYS = 365

type Field = 'name' | 'countries' | 'price' | 'free_over' | 'min_days' | 'max_days'
type Errors = Partial<Record<Field, string>>

/** The problems, in the order of the form. */
function validate(read: (name: string) => string, countries: string[] | null): Errors {
  const errors: Errors = {}
  if (!read('name')) errors.name = 'Name is required'
  // An empty list would mean every country.
  if (countries?.length === 0) errors.countries = 'Choose at least one country'
  if (!isPrice(read('price'))) errors.price = 'Enter a price, or 0 for free'
  const freeOver = read('free_over')
  if (freeOver && (!isPrice(freeOver) || Number(freeOver) === 0)) {
    errors.free_over = 'Enter an amount, or leave it empty'
  }
  const days = ['min_days', 'max_days'] as const
  for (const name of days) {
    if (read(name) && !isWholeNumber(read(name), MAX_DAYS)) {
      errors[name] = `Enter whole days, up to ${MAX_DAYS}`
    }
  }
  const [min, max] = days.map((name) => toNumberOrNull(read(name)))
  if (!errors.min_days && !errors.max_days && min !== null && max !== null && min > max) {
    errors.max_days = "The slowest can't be faster than the fastest"
  }
  return errors
}

interface ShippingRateFormProps {
  rate?: ShippingRate
  onSave: (data: ShippingRateData) => void
  children: ReactNode
}

export default function ShippingRateForm({ rate, onSave, children }: ShippingRateFormProps) {
  const [picked, setPicked] = useState(rate?.countries ?? [])
  const [isEverywhere, setIsEverywhere] = useState(picked.length === 0)
  const [errors, setErrors] = useState<Errors>({})

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const read = readForm(event.currentTarget)
    const found = validate(read, isEverywhere ? null : picked)
    setErrors(found)
    focusFirst(event.currentTarget, found)
    if (Object.keys(found).length > 0) return
    onSave({
      name: read('name'),
      countries: isEverywhere ? [] : picked,
      price: Number(read('price')),
      free_over: toNumberOrNull(read('free_over')),
      min_days: toNumberOrNull(read('min_days')),
      max_days: toNumberOrNull(read('max_days')),
      is_active: read('is_active') === 'on',
    })
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <TextField
        label="Name"
        name="name"
        defaultValue={rate?.name}
        maxLength={100}
        placeholder="Standard shipping"
        error={errors.name}
        autoFocus
      />

      <fieldset className="admin-choice">
        <legend className="form-label">Where</legend>
        <label className="admin-check">
          <input
            type="radio"
            name="where"
            checked={isEverywhere}
            onChange={() => setIsEverywhere(true)}
          />
          Everywhere without its own rate
        </label>
        <label className="admin-check">
          <input
            type="radio"
            name="where"
            checked={!isEverywhere}
            onChange={() => setIsEverywhere(false)}
          />
          Only some countries
        </label>
        {!isEverywhere && (
          <CountryPicker picked={picked} onChange={setPicked} error={errors.countries} />
        )}
      </fieldset>

      <div className="form-row">
        <TextField
          label="Price ($)"
          name="price"
          type="number"
          step="0.01"
          min="0"
          defaultValue={rate?.price.toFixed(2)}
          hint="0 is free"
          error={errors.price}
        />
        <TextField
          label="Free from ($)"
          name="free_over"
          type="number"
          step="0.01"
          min="0"
          defaultValue={rate?.free_over?.toFixed(2)}
          hint="Optional: free when the items cost this much"
          error={errors.free_over}
        />
      </div>
      <div className="form-row">
        <TextField
          label="Fastest, in days"
          name="min_days"
          type="number"
          min="0"
          defaultValue={rate?.min_days ?? undefined}
          hint="Optional"
          error={errors.min_days}
        />
        <TextField
          label="Slowest, in days"
          name="max_days"
          type="number"
          min="0"
          defaultValue={rate?.max_days ?? undefined}
          hint="Optional"
          error={errors.max_days}
        />
      </div>

      <label className="admin-check form-group">
        <input type="checkbox" name="is_active" defaultChecked={rate?.is_active ?? true} />
        Offer at checkout
      </label>
      {children}
    </form>
  )
}
