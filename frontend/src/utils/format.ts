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
