import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import AdminLayout from './components/AdminLayout'
import ErrorBoundary from './components/ErrorBoundary'
import Footer from './components/Footer'
import Header from './components/Header'
import Loading from './components/Loading'
import ProtectedRoute from './components/ProtectedRoute'
import ScrollToTop from './components/ScrollToTop'
import { AuthProvider } from './contexts/AuthContext'
import { CartProvider } from './contexts/CartContext'
import { ToastProvider } from './contexts/ToastContext'
import AboutPage from './pages/AboutPage'
import AccountPage from './pages/AccountPage'
import AppointmentsPage from './pages/AppointmentsPage'
import CartPage from './pages/CartPage'
import CheckoutPage from './pages/CheckoutPage'
import ContactPage from './pages/ContactPage'
import DemoPaymentPage from './pages/DemoPaymentPage'
import ForgotPasswordPage from './pages/ForgotPasswordPage'
import LoginPage from './pages/LoginPage'
import NotFoundPage from './pages/NotFoundPage'
import OrderDetailsPage from './pages/OrderDetailsPage'
import OrdersPage from './pages/OrdersPage'
import ProductDetailPage from './pages/ProductDetailPage'
import ProductsPage from './pages/ProductsPage'
import RegisterPage from './pages/RegisterPage'
import RentalsPage from './pages/RentalsPage'
import ResetPasswordPage from './pages/ResetPasswordPage'
import UnsubscribePage from './pages/UnsubscribePage'
import { queryKeys } from './services/queryKeys'
import { isRefused } from './utils/errors'

// Customers don't download the admin pages.
const AdminMessagesPage = lazy(() => import('./pages/admin/MessagesPage'))
const AdminOrderPage = lazy(() => import('./pages/admin/OrderPage'))
const AdminOrdersPage = lazy(() => import('./pages/admin/OrdersPage'))
const AdminPackingSlipPage = lazy(() => import('./pages/admin/PackingSlipPage'))
const AdminProductFormPage = lazy(() => import('./pages/admin/ProductFormPage'))
const AdminProductsPage = lazy(() => import('./pages/admin/ProductsPage'))
const AdminSettingsPage = lazy(() => import('./pages/admin/SettingsPage'))
const AdminUsersPage = lazy(() => import('./pages/admin/UsersPage'))

const queryClient = new QueryClient({
  defaultOptions: {
    // When offline, fail and say so instead of waiting silently.
    mutations: { networkMode: 'always' },
    queries: {
      networkMode: 'always',
      refetchOnWindowFocus: false,
      retry: (failures, error) => failures < 1 && !isRefused(error),
      staleTime: 60 * 1000,
    },
  },
})
// Customers and other admins change these things too, so an earlier answer may be out of date.
queryClient.setQueryDefaults(queryKeys.admin.all, { staleTime: 0 })

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <CartProvider>
            <ToastProvider>
              <ScrollToTop />
              <div className="app-layout">
                <Header />
                <main className="main-content">
                  <ErrorBoundary>
                    <Suspense fallback={<Loading />}>
                      <Routes>
                        <Route path="/" element={<ProductsPage />} />
                        <Route path="/products" element={<ProductsPage />} />
                        <Route path="/products/:id" element={<ProductDetailPage />} />
                        <Route path="/cart" element={<CartPage />} />
                        <Route path="/login" element={<LoginPage />} />
                        <Route path="/register" element={<RegisterPage />} />
                        <Route path="/account" element={<AccountPage />} />
                        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                        <Route path="/reset-password" element={<ResetPasswordPage />} />
                        <Route path="/rentals" element={<RentalsPage />} />
                        <Route path="/appointments" element={<AppointmentsPage />} />
                        <Route path="/about" element={<AboutPage />} />
                        <Route path="/contact" element={<ContactPage />} />
                        <Route path="/unsubscribe" element={<UnsubscribePage />} />

                        <Route element={<ProtectedRoute />}>
                          <Route path="/checkout" element={<CheckoutPage />} />
                          <Route path="/demo-payment/:sessionId" element={<DemoPaymentPage />} />
                          <Route path="/orders" element={<OrdersPage />} />
                          <Route path="/orders/:id" element={<OrderDetailsPage />} />
                        </Route>

                        <Route element={<ProtectedRoute adminOnly />}>
                          <Route path="/admin" element={<AdminLayout />}>
                            <Route index element={<Navigate to="orders" replace />} />
                            <Route path="orders" element={<AdminOrdersPage />} />
                            <Route path="orders/:id" element={<AdminOrderPage />} />
                            <Route
                              path="orders/:id/packing-slip"
                              element={<AdminPackingSlipPage />}
                            />
                            <Route path="products" element={<AdminProductsPage />} />
                            <Route path="products/new" element={<AdminProductFormPage />} />
                            <Route path="products/:id/edit" element={<AdminProductFormPage />} />
                            <Route path="messages" element={<AdminMessagesPage />} />
                            <Route path="users" element={<AdminUsersPage />} />
                            <Route path="settings" element={<AdminSettingsPage />} />
                          </Route>
                        </Route>

                        <Route path="*" element={<NotFoundPage />} />
                      </Routes>
                    </Suspense>
                  </ErrorBoundary>
                </main>
                <Footer />
              </div>
            </ToastProvider>
          </CartProvider>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
