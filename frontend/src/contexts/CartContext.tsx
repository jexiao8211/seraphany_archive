import { createContext, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import type { CartItem, ShippingAddress } from '../types'

const STORAGE_KEY = 'seraphany_cart'

/** The address of an order that is not placed yet, and who typed it. */
interface TypedAddress {
  userId: number | undefined
  address: ShippingAddress
}

interface CartContextType {
  items: CartItem[]
  itemCount: number
  addItem: (item: Omit<CartItem, 'quantity'>) => void
  removeItem: (id: number) => void
  /** Setting a quantity below 1 removes the item. */
  updateQuantity: (id: number, quantity: number) => void
  /** Also forgets the typed address. */
  clearCart: () => void
  /** Kept while the customer looks at other pages. */
  typedAddress: TypedAddress | null
  setTypedAddress: (typed: TypedAddress) => void
}

const CartContext = createContext<CartContextType | undefined>(undefined)

function isCartItem(item: Partial<CartItem> | null): item is CartItem {
  return (
    typeof item?.id === 'number' &&
    typeof item.name === 'string' &&
    typeof item.price === 'number' &&
    typeof item.quantity === 'number'
  )
}

function readCart(): CartItem[] {
  try {
    // Only reading it already fails in a browser that blocks storage.
    const saved: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]')
    return Array.isArray(saved) ? saved.filter(isCartItem) : []
  } catch {
    return []
  }
}

export function CartProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState(readCart)
  const [typedAddress, setTypedAddress] = useState<TypedAddress | null>(null)

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(items))
    } catch {
      // Storage is full or blocked: the cart still works until the page is closed.
    }
  }, [items])

  // Follow changes made in another tab, or this one would overwrite them.
  useEffect(() => {
    const handleStorage = (event: StorageEvent) => {
      if (event.key === STORAGE_KEY) setItems(readCart())
    }
    window.addEventListener('storage', handleStorage)
    return () => window.removeEventListener('storage', handleStorage)
  }, [])

  const addItem = (added: Omit<CartItem, 'quantity'>) =>
    setItems((current) =>
      current.some((item) => item.id === added.id)
        ? current.map((item) =>
            item.id === added.id ? { ...item, quantity: item.quantity + 1 } : item
          )
        : [...current, { ...added, quantity: 1 }]
    )

  const removeItem = (id: number) => setItems((current) => current.filter((item) => item.id !== id))

  const updateQuantity = (id: number, quantity: number) =>
    quantity < 1
      ? removeItem(id)
      : setItems((current) =>
          current.map((item) => (item.id === id ? { ...item, quantity } : item))
        )

  const value = {
    items,
    itemCount: items.reduce((count, item) => count + item.quantity, 0),
    addItem,
    removeItem,
    updateQuantity,
    clearCart: () => {
      setItems([])
      setTypedAddress(null)
    },
    typedAddress,
    setTypedAddress,
  }
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>
}

export function useCart(): CartContextType {
  const context = useContext(CartContext)
  if (!context) throw new Error('useCart must be used within a CartProvider')
  return context
}
