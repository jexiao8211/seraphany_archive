/** Shapes of the API's requests and responses. Mirrors backend/app/schemas.py. */

export interface User {
  id: number
  email: string
  first_name: string
  last_name: string
  is_admin: boolean
}

export interface Product {
  id: number
  name: string
  description: string
  price: number
  category: string
  images: string[]
  is_available: boolean
}

export type ProductData = Omit<Product, 'id' | 'is_available'>

export interface CartItem {
  id: number
  name: string
  price: number
  quantity: number
  image?: string
}

export type OrderStatus = 'PENDING' | 'CONFIRMED' | 'SHIPPED' | 'DELIVERED' | 'CANCELLED'

export interface OrderItem {
  id: number
  product_id: number
  quantity: number
  price: number
  product_name: string
}

export interface ShippingAddress {
  street: string
  city: string
  state: string
  zip_code: string
  country: string
}

export interface Order {
  id: number
  user_id: number
  items: OrderItem[]
  total_amount: number
  status: OrderStatus
  shipping_address: ShippingAddress | null
  created_at: string
  updated_at: string
}

export interface NewOrder {
  items: Array<{ product_id: number; quantity: number }>
  shipping_address: ShippingAddress
}

export interface LoginCredentials {
  email: string
  password: string
}

export interface RegisterData extends LoginCredentials {
  first_name: string
  last_name: string
}

export interface ImageUploadResult {
  uploaded_paths: string[]
  errors: string[]
}
