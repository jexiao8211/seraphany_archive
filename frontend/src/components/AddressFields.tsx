import { useMemo } from 'react'
import { US_STATES } from '../config/constants'
import type { ShippingAddress } from '../types'
import type { AddressErrors } from '../utils/address'
import { byName } from '../utils/format'
import { SelectField, TextField } from './FormField'

interface AddressFieldsProps {
  address: ShippingAddress
  errors: AddressErrors
  countries: string[]
  onChange: (changes: Partial<ShippingAddress>) => void
}

/** The longest texts are the API's limits. */
export default function AddressFields({
  address,
  errors,
  countries,
  onChange,
}: AddressFieldsProps) {
  const isUS = address.country === 'US'
  const field = (name: keyof ShippingAddress, maxLength: number) => ({
    name,
    maxLength,
    value: address[name],
    error: errors[name],
    onChange: (event: { target: { value: string } }) => onChange({ [name]: event.target.value }),
  })
  const countryOptions = useMemo(() => byName(countries), [countries])

  return (
    <div className="address-fields">
      <SelectField
        label="Country"
        name="country"
        autoComplete="country"
        error={errors.country}
        value={address.country}
        // A state of one country means nothing in another.
        onChange={(event) => onChange({ country: event.target.value, state: '' })}
      >
        <option value="">Choose a country</option>
        {countryOptions.map(({ code, name }) => (
          <option key={code} value={code}>
            {name}
          </option>
        ))}
      </SelectField>
      <TextField label="Full name" autoComplete="name" {...field('full_name', 100)} />
      <TextField label="Street and number" autoComplete="address-line1" {...field('street', 200)} />
      <TextField
        label="Apartment (optional)"
        autoComplete="address-line2"
        {...field('street2', 200)}
      />
      <TextField label="City" autoComplete="address-level2" {...field('city', 100)} />
      {isUS ? (
        <SelectField
          label="State"
          name="state"
          autoComplete="address-level1"
          error={errors.state}
          value={address.state}
          onChange={(event) => onChange({ state: event.target.value })}
        >
          <option value="">Choose a state</option>
          {US_STATES.map((state) => (
            <option key={state}>{state}</option>
          ))}
        </SelectField>
      ) : (
        <TextField
          label="State or region (optional)"
          autoComplete="address-level1"
          {...field('state', 100)}
        />
      )}
      <TextField
        label={isUS ? 'ZIP code' : 'Postal code (optional)'}
        autoComplete="postal-code"
        {...field('zip_code', 20)}
      />
      <TextField label="Phone (optional)" type="tel" autoComplete="tel" {...field('phone', 30)} />
    </div>
  )
}
