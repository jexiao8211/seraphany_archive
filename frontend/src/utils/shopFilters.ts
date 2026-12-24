import type { ProductFilters, ProductSort } from '../types'
import { readPage } from './pages'

export const SORTS: Record<ProductSort, string> = {
  newest: 'Newest',
  price_asc: 'Lowest price',
  price_desc: 'Highest price',
}

const PRICE = /^\d{1,8}(\.\d{1,2})?$/

/** What the shop's address asks for. Leaves out what the API would refuse, such as page "abc". */
export function readShopFilters(params: URLSearchParams): ProductFilters & { page: number } {
  const readNumber = (name: string, format: RegExp) => {
    const value = params.get(name) ?? ''
    return format.test(value) ? Number(value) : undefined
  }
  const sort = params.get('sort') ?? ''
  return {
    page: readPage(params),
    category: params.get('category') || undefined,
    search: params.get('search')?.trim().slice(0, 200) || undefined,
    min_price: readNumber('min_price', PRICE),
    max_price: readNumber('max_price', PRICE),
    in_stock: params.get('in_stock') === 'true' || undefined,
    sort: Object.keys(SORTS).includes(sort) ? (sort as ProductSort) : undefined,
  }
}
