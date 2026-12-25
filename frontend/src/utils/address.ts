import { US_STATES } from '../config/constants'
import type { ShippingAddress, User } from '../types'
import { getCountryName } from './format'

export type AddressErrors = Partial<Record<keyof ShippingAddress, string>>

/** What the address form starts with: the last address used, if the shop still delivers there. */
export function getInitialAddress(
  user: User | null,
  last: ShippingAddress | null | undefined,
  countries: string[]
): ShippingAddress {
  if (last && countries.includes(last.country)) {
    const isBadState = last.country === 'US' && !US_STATES.includes(last.state)
    return { ...last, state: isBadState ? '' : last.state }
  }
  const onlyCountry = countries.length === 1 ? countries[0] : ''
  return {
    full_name: user ? `${user.first_name} ${user.last_name}` : '',
    street: '',
    street2: '',
    city: '',
    state: '',
    zip_code: '',
    country: countries.includes('US') ? 'US' : onlyCountry,
    phone: '',
  }
}

/** Keep in step with ShippingAddress in the backend's schemas.py. */
export function findAddressErrors(address: ShippingAddress): AddressErrors {
  const errors: AddressErrors = {}
  if (!address.country) errors.country = 'Choose a country'
  if (!address.full_name.trim()) errors.full_name = 'Enter a name'
  if (!address.street.trim()) errors.street = 'Enter a street and number'
  if (!address.city.trim()) errors.city = 'Enter a city'
  if (address.country === 'US') {
    if (!address.state) errors.state = 'Choose a state'
    if (!address.zip_code.trim()) errors.zip_code = 'Enter a ZIP code'
  }
  return errors
}

/** The address as it goes on a parcel, without empty lines. First-version orders lack some parts. */
export function getAddressLines(address: ShippingAddress): string[] {
  const place = [address.city, address.state].filter(Boolean).join(', ')
  return [
    address.full_name,
    address.street,
    address.street2,
    [place, address.zip_code].filter(Boolean).join(' '),
    getCountryName(address.country),
  ].filter(Boolean)
}
