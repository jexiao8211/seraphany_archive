import { isAxiosError } from 'axios'

/** The API sends `detail` as a sentence, or as a list of field problems for a 422. */
export function getErrorMessage(error: unknown, fallback: string): string {
  if (!isAxiosError(error)) return fallback
  const detail: unknown = error.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') {
    const field = String(detail[0].loc?.at(-1) ?? '').replace('_', ' ')
    return field ? `${field}: ${detail[0].msg}` : detail[0].msg
  }
  return fallback
}

/** Whether the item does not exist, or belongs to someone else. Trying again won't help. */
export function isNotFound(error: unknown): boolean {
  return isAxiosError(error) && [403, 404].includes(error.response?.status ?? 0)
}
