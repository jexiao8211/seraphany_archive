import { act, renderHook } from '@testing-library/react'
import { StrictMode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { CartProvider, useCart } from '../contexts/CartContext'

const KEY = 'seraphany_cart'
const dress = { id: 1, name: 'Silk Dress', price: 19.99, image: '' }
const renderCart = () => renderHook(useCart, { wrapper: CartProvider }).result

describe('cart', () => {
  it('adds, counts and removes', () => {
    const cart = renderCart()
    act(() => cart.current.addItem(dress))
    act(() => cart.current.addItem(dress))
    expect(cart.current.itemCount).toBe(2)
    act(() => cart.current.updateQuantity(1, 0))
    expect(cart.current.items).toEqual([])
  })

  it('never overwrites a saved cart while starting up', () => {
    const saved = JSON.stringify([{ ...dress, quantity: 2 }])
    localStorage.setItem(KEY, saved)
    const writes: string[] = []
    const original = Storage.prototype.setItem
    Storage.prototype.setItem = function (key, value) {
      writes.push(value)
      original.call(this, key, value)
    }
    renderHook(useCart, {
      wrapper: ({ children }) => (
        <StrictMode>
          <CartProvider>{children}</CartProvider>
        </StrictMode>
      ),
    })
    Storage.prototype.setItem = original
    expect(new Set(writes)).toEqual(new Set([saved]))
  })

  it('keeps working when the browser refuses to save it', () => {
    const save = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('full', 'QuotaExceededError')
    })
    const cart = renderCart()
    act(() => cart.current.addItem(dress))
    expect(cart.current.itemCount).toBe(1)
    save.mockRestore()
  })

  it('starts empty when the browser refuses to read it', () => {
    const read = vi.spyOn(window, 'localStorage', 'get').mockImplementation(() => {
      throw new DOMException('blocked', 'SecurityError')
    })
    try {
      const cart = renderCart()
      act(() => cart.current.addItem(dress))
      expect(cart.current.itemCount).toBe(1)
    } finally {
      read.mockRestore()
    }
  })

  it.each(['not json', '{"a":1}', '[null, {"id":1}]'])('starts empty from bad data: %s', (bad) => {
    localStorage.setItem(KEY, bad)
    expect(renderCart().current.items).toEqual([])
  })
})
