import { AxiosError } from 'axios'
import type { AxiosResponse } from 'axios'
import { describe, expect, it } from 'vitest'
import { getErrorMessage } from '../utils/errors'
import { formatPrice, getCountryName } from '../utils/format'
import { getImageUrl, getThumbnailUrl, PLACEHOLDER_IMAGE } from '../utils/images'

const apiError = (detail: unknown) =>
  new AxiosError('x', '', undefined, null, { data: { detail } } as AxiosResponse)

describe('getErrorMessage', () => {
  it('uses the sentence the API sent', () => {
    expect(getErrorMessage(apiError('Email already registered'), 'fallback')).toBe(
      'Email already registered'
    )
  })
  it('reads the first problem of a validation error', () => {
    const detail = [{ loc: ['body', 'zip_code'], msg: 'Field required' }]
    expect(getErrorMessage(apiError(detail), 'fallback')).toBe('zip code: Field required')
  })
  it('falls back when there is nothing readable', () => {
    expect(getErrorMessage(apiError({ odd: true }), 'fallback')).toBe('fallback')
    expect(getErrorMessage(new Error('boom'), 'fallback')).toBe('fallback')
  })
})

describe('image addresses', () => {
  it('uses the small copy of an uploaded photo in lists', () => {
    expect(getImageUrl('/uploads/products/a_full.webp')).toBe('/uploads/products/a_full.webp')
    expect(getThumbnailUrl('/uploads/products/a_full.webp')).toBe('/uploads/products/a_thumb.webp')
  })
  it('leaves photos without a small copy alone', () => {
    expect(getThumbnailUrl('https://example.com/a.jpg')).toBe('https://example.com/a.jpg')
  })
  it('stands in for a missing photo', () => {
    expect(getImageUrl(undefined)).toBe(PLACEHOLDER_IMAGE)
    expect(getThumbnailUrl(null)).toBe(PLACEHOLDER_IMAGE)
  })
})

describe('getCountryName', () => {
  it('names a code, and leaves the text of an old order as it is', () => {
    expect(getCountryName('US')).toBe('United States')
    expect(getCountryName('Holland')).toBe('Holland')
  })
})

it('formats prices with cents and thousands', () => {
  expect(formatPrice(1234.5)).toBe('$1,234.50')
})
