import { useQuery } from '@tanstack/react-query'
import { getAllCountries } from '../../services/api'
import { queryKeys } from '../../services/queryKeys'
import { byName } from '../../utils/format'

/** Every country a rate can be for, in alphabetical order. Empty until loaded. */
export function useCountries() {
  const { data = [] } = useQuery({
    queryKey: queryKeys.admin.countries,
    queryFn: getAllCountries,
    select: byName,
    staleTime: 'static', // the list never changes, whatever an admin does
  })
  return data
}
