import type { CartItem, Quote } from '../types'

export interface CartLine extends CartItem {
  /** How many can be bought. Undefined until the API has said. */
  available?: number
  /** Why this line can't be ordered as it is. */
  problem?: string
  /** What the item cost when it was added, if that has changed. */
  oldPrice?: number
}

function findProblem(quantity: number, { name, available }: Quote['lines'][number]) {
  if (name === null) return 'No longer for sale'
  if (available === 0) return 'Sold out'
  return available < quantity ? `Only ${available} left` : undefined
}

/** The cart with the prices and stock of this moment, as far as they are known. */
export function getCartLines(items: CartItem[], quote: Quote | undefined): CartLine[] {
  return items.map((item) => {
    const current = quote?.lines.find((line) => line.product_id === item.id)
    if (!current) return item
    const problem = findProblem(item.quantity, current)
    if (current.name === null) return { ...item, available: 0, problem }
    return {
      ...item,
      name: current.name,
      price: current.price,
      available: current.available,
      problem,
      oldPrice: current.price === item.price ? undefined : item.price,
    }
  })
}

/** Leaves out what can't be bought at all. */
export const getSubtotal = (lines: CartLine[]): number =>
  lines.reduce(
    (sum, { available, price, quantity }) => (available === 0 ? sum : sum + price * quantity),
    0
  )
