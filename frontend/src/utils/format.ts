const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

export const formatPrice = (amount: number): string => dollars.format(amount)

export const formatDate = (iso: string): string => new Date(iso).toLocaleDateString()

export const capitalize = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1)
