import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { US_STATES } from '../../config/constants'
import type { TaxRate, TaxRateData } from '../../types'
import { FormField, TextField } from '../FormField'
import { useCountries } from './useCountries'
import { focusFirst, readForm } from './fields'

const isPercent = (text: string) => /^\d{1,3}(\.\d{1,3})?$/.test(text) && Number(text) <= 100

interface TaxRateFormProps {
  rate?: TaxRate
  onSave: (data: TaxRateData) => void
  children: ReactNode
}

export default function TaxRateForm({ rate, onSave, children }: TaxRateFormProps) {
  const countries = useCountries()
  const [country, setCountry] = useState(rate?.country ?? 'US')
  const [errors, setErrors] = useState<{ percent?: string }>({})

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const read = readForm(event.currentTarget)
    const found = isPercent(read('percent'))
      ? {}
      : { percent: 'Enter a percentage from 0 to 100, such as 8.875' }
    setErrors(found)
    focusFirst(event.currentTarget, found)
    if ('percent' in found) return
    onSave({
      country,
      state: read('state'), // empty for the countries that have no state field here
      percent: Number(read('percent')),
      applies_to_shipping: read('applies_to_shipping') === 'on',
    })
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="form-row">
        <FormField label="Country" htmlFor="country">
          <select
            id="country"
            value={country}
            onChange={(event) => setCountry(event.target.value)}
            className="form-input"
            autoFocus
          >
            {countries.map(({ code, name }) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
        </FormField>
        {country === 'US' && (
          <FormField label="State" htmlFor="state">
            <select id="state" name="state" defaultValue={rate?.state ?? ''} className="form-input">
              <option value="">Whole country</option>
              {US_STATES.map((state) => (
                <option key={state}>{state}</option>
              ))}
            </select>
          </FormField>
        )}
      </div>
      <TextField
        label="Tax (%)"
        name="percent"
        type="number"
        step="0.001"
        min="0"
        max="100"
        defaultValue={rate?.percent}
        error={errors.percent}
      />
      <label className="admin-check form-group">
        <input
          type="checkbox"
          name="applies_to_shipping"
          defaultChecked={rate?.applies_to_shipping}
        />
        Tax the shipping too
      </label>
      {children}
    </form>
  )
}
