import { AxiosError } from 'axios'
import type { AxiosResponse } from 'axios'
import { describe, expect, it } from 'vitest'
import { API_BASE_URL } from '../config/constants'
import { getErrorMessage } from '../utils/errors'
import { formatPrice } from '../utils/format'
import { getImageUrl, PLACEHOLDER_IMAGE } from '../utils/images'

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

describe('getImageUrl', () => {
  it('leaves full addresses alone and points paths at the API', () => {
    expect(getImageUrl('https://example.com/a.jpg')).toBe('https://example.com/a.jpg')
    expect(getImageUrl('/uploads/a.jpg')).toBe(`${API_BASE_URL}/uploads/a.jpg`)
    expect(getImageUrl(undefined)).toBe(PLACEHOLDER_IMAGE)
  })
})

it('formats prices with cents and thousands', () => {
  expect(formatPrice(1234.5)).toBe('$1,234.50')
})
