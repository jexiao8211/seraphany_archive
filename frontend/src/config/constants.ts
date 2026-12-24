// Keep in step with the backend: MAX_FILE_SIZE in config.py and the types in storage.py
export const MAX_FILE_SIZE_MB = 5
export const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
export const MAX_IMAGES_PER_PRODUCT = 10

export const MIN_PASSWORD_LENGTH = 8

/** What the product form offers. The shop's own menu lists the categories that are in use. */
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

// Keep in step with US_STATES in the backend's places.py
export const US_STATES =
  'AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY AA AE AP'.split(
    ' '
  )
