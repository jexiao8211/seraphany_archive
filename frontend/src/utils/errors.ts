import { isAxiosError } from 'axios'

/** The sentence the API sent as `detail`, or the fallback when it sent none. */
export function getErrorMessage(error: unknown, fallback: string): string {
  const detail: unknown = isAxiosError(error) && error.response?.data?.detail
  return typeof detail === 'string' ? detail : fallback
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
