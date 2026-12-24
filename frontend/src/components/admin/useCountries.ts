import { useQuery } from '@tanstack/react-query'
import { getAllCountries } from '../../services/api'
import { queryKeys } from '../../services/queryKeys'
import { getCountryName } from '../../utils/format'

const byName = (codes: string[]) =>
  codes
    .map((code) => ({ code, name: getCountryName(code) }))
    .sort((a, b) => a.name.localeCompare(b.name))

/** Every country a rate can be for, in alphabetical order. Empty until loaded. */
export function useCountries() {
  const { data = [] } = useQuery({
    queryKey: queryKeys.admin.countries,
    queryFn: getAllCountries,
    select: byName,
    staleTime: Infinity,
  })
  return data
}
