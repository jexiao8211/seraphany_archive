import { API_BASE_URL } from '../config/constants'

export const PLACEHOLDER_IMAGE = '/placeholder.svg'

/** Uploaded images are stored as paths on the API server. Full URLs are left alone. */
export function getImageUrl(path: string | undefined): string {
  if (!path) return PLACEHOLDER_IMAGE
  return /^https?:\/\//.test(path) ? path : `${API_BASE_URL}${path}`
}
