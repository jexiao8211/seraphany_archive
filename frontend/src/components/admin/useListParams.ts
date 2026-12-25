import { useSearchParams } from 'react-router-dom'
import { readPage } from '../../utils/pages'

/** A list's filters and page number. They live in the address, so Back and reload keep them. */
export function useListParams() {
  const [params, setParams] = useSearchParams()

  return {
    get: (name: string) => params.get(name) ?? '',
    page: readPage(params),
    /** An empty value removes the filter. The list starts again at its first page. */
    setFilter: (name: string, value: string) =>
      setParams(
        (current) => {
          current.delete('page')
          if (value) current.set(name, value)
          else current.delete(name)
          return current
        },
        { replace: true }
      ),
    setPage: (page: number) => {
      setParams((current) => {
        current.set('page', String(page))
        return current
      })
      window.scrollTo(0, 0)
    },
  }
}
