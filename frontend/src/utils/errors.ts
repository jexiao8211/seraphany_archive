import { isAxiosError } from 'axios'

/** The API sends `detail` as a sentence, or as a list of field problems for a 422. */
export function getErrorMessage(error: unknown, fallback: string): string {
  if (!isAxiosError(error)) return fallback
  const detail: unknown = error.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') {
    const message = detail[0].msg.replace(/^Value error, /, '')
    // Problems with the whole body or a list entry have no field name to show.
    const field: unknown = detail[0].loc?.at(-1)
    return typeof field === 'string' && !['body', 'shipping_address'].includes(field)
      ? `${field.replaceAll('_', ' ')}: ${message}`
      : message
  }
  return fallback
}

/** Whether the item does not exist, or belongs to someone else. */
export function isNotFound(error: unknown): boolean {
  return isAxiosError(error) && [403, 404].includes(error.response?.status ?? 0)
}

/** Whether the API says that this browser is not logged in. */
export function isLoggedOut(error: unknown): boolean {
  return isAxiosError(error) && error.response?.status === 401
}

/** Whether the API understood the request and said no. Trying the same again won't help. */
export function isRefused(error: unknown): boolean {
  const status = isAxiosError(error) ? (error.response?.status ?? 0) : 0
  return status >= 400 && status < 500
}
