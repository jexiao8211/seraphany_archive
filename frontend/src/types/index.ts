/** Shapes of the API's requests and responses. Mirrors backend/app/schemas.py. */

/** One page of a longer list. */
export interface Page<T> {
  items: T[]
  total: number
  page: number
  limit: number
}

export interface User {
  id: number
  email: string
  first_name: string
  last_name: string
  is_admin: boolean
}

export interface LoginCredentials {
  email: string
  password: string
}

export interface ProfileData {
  first_name: string
  last_name: string
}

export type RegisterData = LoginCredentials & ProfileData

// Products

export interface Product {
  id: number
  name: string
  description: string
  price: number
  category: string
  images: string[]
  stock: number
  /** False once an admin has removed it from the shop. */
  is_available: boolean
}

export type ProductData = Omit<Product, 'id' | 'is_available'>

export type ProductSort = 'newest' | 'price_asc' | 'price_desc'

export interface ProductFilters {
  page?: number
  limit?: number
  category?: string
  search?: string
  min_price?: number
  max_price?: number
  in_stock?: boolean
  sort?: ProductSort
}

export interface AdminProductFilters {
  page?: number
  limit?: number
  category?: string
  search?: string
  /** Show what was taken out of the shop, instead of what is in it. */
  removed?: boolean
}

export interface ImageUploadResult {
  uploaded_paths: string[]
  errors: string[]
}

// Cart, prices and orders

export interface CartItem {
  id: number
  name: string
  price: number
  quantity: number
  image?: string
}

export interface OrderLine {
  product_id: number
  quantity: number
}

export interface QuoteRequest {
  items: OrderLine[]
  country?: string
  state?: string
  shipping_rate_id?: number
}

export interface ShippingOption {
  id: number
  name: string
  price: number
  min_days: number | null
  max_days: number | null
}

export interface Quote {
  lines: Array<{
    product_id: number
    /** Null when the product no longer exists. */
    name: string | null
    price: number
    image: string | null
    quantity: number
    /** How many can be bought. Less than quantity means the cart must change. */
    available: number
  }>
  subtotal: number
  /** Empty until a country is given, and when the shop does not deliver there. */
  shipping_options: ShippingOption[]
  shipping_rate_id: number | null
  /** Null until a country is given. */
  shipping_amount: number | null
  tax_amount: number | null
  total: number
}

export interface ShippingAddress {
  full_name: string
  street: string
  street2: string
  city: string
  state: string
  zip_code: string
  /** Two-letter code. Orders from the first version may hold any text. */
  country: string
  phone: string
}

export interface NewOrder {
  items: OrderLine[]
  shipping_address: ShippingAddress
  shipping_rate_id: number
  /** The total on the screen. The API refuses the order if the real one is different. */
  expected_total: number
  /** Sending the same key again returns the same order, so a retry can't order twice. */
  checkout_key: string
}

export type OrderStatus = 'PENDING' | 'CONFIRMED' | 'SHIPPED' | 'DELIVERED' | 'CANCELLED'
export type PaymentStatus = 'UNPAID' | 'PAID' | 'REFUND_PENDING' | 'REFUNDED' | 'REFUND_FAILED'

export interface OrderItem {
  id: number
  product_id: number
  quantity: number
  price: number
  product_name: string
  image: string | null
}

export interface Order {
  id: number
  subtotal: number
  shipping_amount: number
  tax_amount: number
  total_amount: number
  status: OrderStatus
  payment_status: PaymentStatus
  shipping_address: ShippingAddress | null
  shipping_method: string | null
  items: OrderItem[]
  can_pay: boolean
  can_cancel: boolean
  /** Until when an unpaid order can be paid. */
  pay_until: string | null
  /** When an unpaid order is cancelled by itself, a few minutes later. */
  expires_at: string | null
  paid_at: string | null
  carrier: string | null
  tracking_number: string | null
  tracking_url: string | null
  shipped_at: string | null
  delivered_at: string | null
  cancelled_at: string | null
  created_at: string
}

export interface AdminOrder extends Order {
  customer_name: string
  customer_email: string
  /** "stripe", "demo", or "manual" when an admin marked it as paid. */
  payment_provider: string | null
  payment_ref: string | null
  can_mark_paid: boolean
  /** The money came outside the website, so an admin has to pay it back themselves. */
  needs_manual_refund: boolean
  refunds: Array<{
    id: number
    amount: number
    status: 'QUEUED' | 'PROCESSING' | 'SUCCEEDED' | 'FAILED'
    error: string | null
  }>
}

export interface AdminOrderFilters {
  page?: number
  limit?: number
  status?: OrderStatus
  /** Only orders with a refund that failed, or that has to be paid by hand. */
  refund_problems?: boolean
  /** An order number, or part of the customer's name or email. */
  search?: string
}

export interface Shipment {
  carrier: string
  tracking_number: string
}

/** What needs doing, for the top of the admin pages. */
export interface AdminSummary {
  orders_to_ship: number
  refunds_to_fix: number
  new_messages: number
  /** Emails that the shop gave up on. */
  failed_emails: number
}

// How the shop is set up

export interface ShopConfig {
  /** "off" closes checkout. "demo" is a pretend payment page for trying things out. */
  payments: 'stripe' | 'demo' | 'off'
  /** Codes of the countries the shop delivers to. */
  countries: string[]
  carriers: string[]
}

export interface ShippingRateData {
  name: string
  /** Empty means every country that no other rate names. */
  countries: string[]
  price: number
  free_over: number | null
  min_days: number | null
  max_days: number | null
  is_active: boolean
}

export type ShippingRate = ShippingRateData & { id: number }

export interface TaxRateData {
  country: string
  /** Empty means the whole country. */
  state: string
  percent: number
  applies_to_shipping: boolean
}

export type TaxRate = TaxRateData & { id: number }

// Messages

export type MessageTopic = 'general' | 'rental' | 'appointment'

export interface NewMessage {
  topic: MessageTopic
  name: string
  email: string
  message: string
  /** YYYY-MM-DD */
  preferred_date?: string
}

export interface ContactMessage extends Required<Omit<NewMessage, 'preferred_date'>> {
  id: number
  preferred_date: string | null
  is_done: boolean
  created_at: string
}
