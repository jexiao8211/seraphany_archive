import type { ShippingOption } from '../types'

const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const countryNames = new Intl.DisplayNames(['en'], { type: 'region' })

export const formatPrice = (amount: number): string => dollars.format(amount)

export const formatDate = (iso: string): string => new Date(iso).toLocaleDateString()

export const formatTime = (iso: string): string =>
  new Date(iso).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })

export const capitalize = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1)

/** "US" becomes "United States". Orders from the first version hold any text, which stays as is. */
export const getCountryName = (code: string): string =>
  /^[A-Z]{2}$/.test(code) ? (countryNames.of(code) ?? code) : code

/** Countries with their names, in alphabetical order. */
export const byName = (codes: string[]) =>
  codes
    .map((code) => ({ code, name: getCountryName(code) }))
    .sort((a, b) => a.name.localeCompare(b.name))

const countDays = (days: number): string => (days === 1 ? '1 day' : `${days} days`)

/** How long a delivery takes, such as "3–5 days". Empty when the shop does not say. */
export function formatDays({
  min_days: min,
  max_days: max,
}: Pick<ShippingOption, 'min_days' | 'max_days'>): string {
  if (max === null) return min === null ? '' : `from ${countDays(min)}`
  if (min === null) return `up to ${countDays(max)}`
  return min === max ? countDays(max) : `${min}–${countDays(max)}`
}

/** A link that starts a mail. Encoded, because an address may hold a ? or %. */
export const getMailLink = (email: string, subject: string): string =>
  `mailto:${encodeURIComponent(email).replace('%40', '@')}?subject=${encodeURIComponent(subject)}`
