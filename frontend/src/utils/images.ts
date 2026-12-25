export const PLACEHOLDER_IMAGE = '/placeholder.svg'

export function getImageUrl(address: string | null | undefined): string {
  return address || PLACEHOLDER_IMAGE
}

/** The small copy that the API saves next to each uploaded photo. For lists. */
export function getThumbnailUrl(address: string | null | undefined): string {
  return getImageUrl(address).replace(/_full\.webp$/, '_thumb.webp')
}
