function getApiBaseUrl(): string {
  const url = import.meta.env.VITE_API_BASE_URL?.trim().replace(/\/+$/, '')
  if (!url) {
    if (import.meta.env.PROD) {
      console.error(
        'VITE_API_BASE_URL was not set when this site was built, so it cannot load data.'
      )
    }
    return 'http://localhost:8000'
  }
  return /^https?:\/\//.test(url) ? url : `https://${url}`
}

export const API_BASE_URL = getApiBaseUrl()

// Keep in step with the backend: MAX_FILE_SIZE in config.py and the types in storage.py
export const MAX_FILE_SIZE_MB = 5
export const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
export const MAX_IMAGES_PER_PRODUCT = 10

export const MIN_PASSWORD_LENGTH = 8

export const CATEGORIES = [
  'accessories',
  'bags',
  'coats',
  'dresses',
  'jackets',
  'pants',
  'shoes',
  'shorts',
  'skirts',
  'tops',
]
