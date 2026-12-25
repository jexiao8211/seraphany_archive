// The limits and states here repeat the backend's rules. Its tests/test_same_rules.py compares them.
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

export const US_STATES =
  'AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY AA AE AP'.split(
    ' '
  )
