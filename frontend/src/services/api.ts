import axios from 'axios'
import type {
  AdminOrder,
  AdminOrderFilters,
  AdminProductFilters,
  AdminSummary,
  ContactMessage,
  ImageUploadResult,
  LoginCredentials,
  NewMessage,
  NewOrder,
  Order,
  Page,
  Product,
  ProductData,
  ProductFilters,
  ProfileData,
  Quote,
  QuoteRequest,
  RegisterData,
  Shipment,
  ShippingRate,
  ShippingRateData,
  ShopConfig,
  TaxRate,
  TaxRateData,
  User,
} from '../types'

// The login is a cookie that scripts can't read. The browser sends it along by itself.
const api = axios.create({ baseURL: '/api', timeout: 30_000 })

let handleSessionExpired = () => {}

/** AuthContext uses this to sign the user out when the API stops accepting their session. */
export function onSessionExpired(handler: () => void): void {
  handleSessionExpired = handler
}

api.interceptors.response.use(undefined, (error) => {
  if (axios.isAxiosError(error) && error.response?.status === 401) handleSessionExpired()
  return Promise.reject(error)
})

async function get<T>(url: string, params?: object): Promise<T> {
  return (await api.get<T>(url, { params })).data
}

async function post<T>(url: string, body?: object): Promise<T> {
  return (await api.post<T>(url, body)).data
}

async function put<T>(url: string, body: object): Promise<T> {
  return (await api.put<T>(url, body)).data
}

async function remove(url: string): Promise<void> {
  await api.delete(url)
}

// Accounts

export const login = (credentials: LoginCredentials) => post<User>('/auth/login', credentials)

/** Creates the account and logs in to it. */
export const register = (user: RegisterData) => post<User>('/auth/register', user)

export const logout = () => post<void>('/auth/logout')

export const getCurrentUser = () => get<User>('/auth/me')

export const updateProfile = (profile: ProfileData) => put<User>('/auth/me', profile)

/** Logs out every other browser. */
export const changePassword = (passwords: { current_password: string; new_password: string }) =>
  post<void>('/auth/change-password', passwords)

/** Succeeds whether or not the address has an account. */
export const requestPasswordReset = (email: string) =>
  post<void>('/auth/forgot-password', { email })

export const resetPassword = (reset: { token: string; password: string }) =>
  post<void>('/auth/reset-password', reset)

// Products

export const getProducts = (filters: ProductFilters = {}) =>
  get<Page<Product>>('/products', filters)

export const getProduct = (id: number) => get<Product>(`/products/${id}`)

/** The categories that have something in them. */
export const getCategories = () => get<string[]>('/products/categories')

// Cart, orders and payment

export const getShopConfig = () => get<ShopConfig>('/config')

/** Current prices and stock for a cart, and the full cost once a country is given. */
export const getQuote = (request: QuoteRequest) => post<Quote>('/orders/quote', request)

export const createOrder = (order: NewOrder) => post<Order>('/orders', order)

export const getOrders = (filters: { page?: number; limit?: number } = {}) =>
  get<Page<Order>>('/orders', filters)

export const getOrder = (id: number) => get<Order>(`/orders/${id}`)

export const cancelOrder = (id: number) => post<Order>(`/orders/${id}/cancel`)

/** Returns the address of the page to pay on. */
export const startPayment = async (id: number) =>
  (await post<{ url: string }>(`/orders/${id}/pay`)).url

/** Asks the payment company whether an order has been paid, in case its message is late. */
export const checkPayment = (id: number) => post<Order>(`/orders/${id}/check-payment`)

export const getDemoPayment = (sessionId: string) => get<Order>(`/payments/demo/${sessionId}`)

export const finishDemoPayment = (sessionId: string, outcome: 'pay' | 'decline') =>
  post<Order>(`/payments/demo/${sessionId}`, { outcome })

// Messages

export const sendMessage = (message: NewMessage) => post<void>('/contact', message)

export const subscribe = (email: string) => post<void>('/newsletter', { email })

export const unsubscribe = (token: string) => post<void>('/newsletter/unsubscribe', { token })

// Admin

export const getAdminSummary = () => get<AdminSummary>('/admin/summary')

/** Sends the emails again that the shop gave up on. */
export const retryEmails = () => post<void>('/admin/emails/retry')

export const getAdminProducts = (filters: AdminProductFilters = {}) =>
  get<Page<Product>>('/admin/products', filters)

export const createProduct = (product: ProductData) => post<Product>('/products', product)

/** Changes only the fields given. */
export const updateProduct = (
  id: number,
  changes: Partial<ProductData & Pick<Product, 'is_available'>>
) => put<Product>(`/products/${id}`, changes)

export const deleteProduct = (id: number) => remove(`/products/${id}`)

export function uploadProductImages(files: File[]): Promise<ImageUploadResult> {
  const form = new FormData()
  files.forEach((file) => form.append('files', file))
  return api
    .post<ImageUploadResult>('/upload/product-images', form, { timeout: 0 }) // photos can be slow
    .then(({ data }) => data)
}

export const getAdminOrders = (filters: AdminOrderFilters = {}) =>
  get<Page<AdminOrder>>('/admin/orders', filters)

export const getAdminOrder = (id: number) => get<AdminOrder>(`/admin/orders/${id}`)

export const markOrderPaid = (id: number) => post<AdminOrder>(`/admin/orders/${id}/mark-paid`)

/** Also corrects the tracking of an order that was already sent. */
export const shipOrder = (id: number, shipment: Shipment) =>
  post<AdminOrder>(`/admin/orders/${id}/ship`, shipment)

export const markOrderDelivered = (id: number) => post<AdminOrder>(`/admin/orders/${id}/deliver`)

/** Cancels, puts the items back on sale and refunds what was paid. */
export const cancelOrderAsAdmin = (id: number) => post<AdminOrder>(`/admin/orders/${id}/cancel`)

/** For money that an admin gave back outside the website. */
export const markOrderRefunded = (id: number) =>
  post<AdminOrder>(`/admin/orders/${id}/mark-refunded`)

export const retryRefund = (id: number) => post<AdminOrder>(`/admin/orders/${id}/retry-refund`)

export const getUsers = (filters: { page?: number; limit?: number; search?: string } = {}) =>
  get<Page<User>>('/admin/users', filters)

export const setUserAdmin = (id: number, isAdmin: boolean) =>
  put<User>(`/admin/users/${id}/admin-status`, { is_admin: isAdmin })

export const getMessages = (filters: { page?: number; limit?: number; done?: boolean } = {}) =>
  get<Page<ContactMessage>>('/admin/messages', filters)

export const setMessageDone = (id: number, isDone: boolean) =>
  put<ContactMessage>(`/admin/messages/${id}`, { is_done: isDone })

/** A plain link to this downloads the newsletter list. */
export const NEWSLETTER_CSV_URL = '/api/admin/newsletter.csv'

/** Every country code that a rate can be for. */
export const getAllCountries = () => get<string[]>('/admin/countries')

export const getShippingRates = () => get<ShippingRate[]>('/admin/shipping-rates')

/** Creates a rate, or replaces the one with this id. */
export const saveShippingRate = (rate: ShippingRateData, id?: number) =>
  id === undefined
    ? post<ShippingRate>('/admin/shipping-rates', rate)
    : put<ShippingRate>(`/admin/shipping-rates/${id}`, rate)

export const deleteShippingRate = (id: number) => remove(`/admin/shipping-rates/${id}`)

export const getTaxRates = () => get<TaxRate[]>('/admin/tax-rates')

/** Creates a rate, or replaces the one with this id. */
export const saveTaxRate = (rate: TaxRateData, id?: number) =>
  id === undefined
    ? post<TaxRate>('/admin/tax-rates', rate)
    : put<TaxRate>(`/admin/tax-rates/${id}`, rate)

export const deleteTaxRate = (id: number) => remove(`/admin/tax-rates/${id}`)
