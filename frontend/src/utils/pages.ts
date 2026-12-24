const PAGE = /^[1-9]\d{0,5}$/

/** The page number in an address. Anything else, such as "abc", is page 1. */
export function readPage(params: URLSearchParams): number {
  const page = params.get('page') ?? ''
  return PAGE.test(page) ? Number(page) : 1
}
