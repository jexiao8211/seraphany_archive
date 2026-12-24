import axios from 'axios'
import { API_BASE_URL } from '../config/constants'
import type {
  ImageUploadResult,
  LoginCredentials,
  NewOrder,
  Order,
  Product,
  ProductData,
  RegisterData,
  User,
} from '../types'
import { authStorage } from '../utils/auth'

const api = axios.create({ baseURL: API_BASE_URL })

api.interceptors.request.use((config) => {
  const token = authStorage.getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let handleSessionExpired = () => {}

/** AuthContext uses this to sign the user out when the API stops accepting their token. */
export function onSessionExpired(handler: () => void): void {
  handleSessionExpired = handler
}

api.interceptors.response.use(undefined, (error) => {
  if (axios.isAxiosError(error) && error.response?.status === 401 && authStorage.getToken()) {
    handleSessionExpired()
  }
  return Promise.reject(error)
})

// Products

export interface ProductFilters {
  category?: string
  search?: string
  limit?: number
}

export async function getProducts(params: ProductFilters = {}): Promise<Product[]> {
  const { data } = await api.get<{ items: Product[] }>('/products', { params })
  return data.items
}

export async function getProduct(id: number): Promise<Product> {
  return (await api.get<Product>(`/products/${id}`)).data
}

export async function createProduct(product: ProductData): Promise<Product> {
  return (await api.post<Product>('/products', product)).data
}

export async function updateProduct(id: number, product: ProductData): Promise<Product> {
  return (await api.put<Product>(`/products/${id}`, product)).data
}

export async function deleteProduct(id: number): Promise<Product> {
  return (await api.delete<Product>(`/products/${id}`)).data
}

export async function uploadProductImages(files: File[]): Promise<ImageUploadResult> {
  const form = new FormData()
  files.forEach((file) => form.append('files', file))
  return (await api.post<ImageUploadResult>('/upload/product-images', form)).data
}

// Accounts

/** Returns the access token. */
export async function login(credentials: LoginCredentials): Promise<string> {
  return (await api.post<{ access_token: string }>('/auth/login', credentials)).data.access_token
}

export async function register(user: RegisterData): Promise<User> {
  return (await api.post<User>('/auth/register', user)).data
}

export async function getCurrentUser(): Promise<User> {
  return (await api.get<User>('/auth/me')).data
}

// Orders

export async function createOrder(order: NewOrder): Promise<Order> {
  return (await api.post<Order>('/orders', order)).data
}

export async function getUserOrders(): Promise<Order[]> {
  return (await api.get<Order[]>('/orders')).data
}

export async function getOrder(id: number): Promise<Order> {
  return (await api.get<Order>(`/orders/${id}`)).data
}

export async function cancelOrder(id: number): Promise<void> {
  await api.post(`/orders/${id}/cancel`)
}
