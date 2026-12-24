import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Footer from './components/Footer'
import Header from './components/Header'
import ProtectedRoute from './components/ProtectedRoute'
import ScrollToTop from './components/ScrollToTop'
import { AuthProvider } from './contexts/AuthContext'
import { CartProvider } from './contexts/CartContext'
import { ToastProvider } from './contexts/ToastContext'
import AboutPage from './pages/AboutPage'
import { AdminProductCreatePage, AdminProductEditPage } from './pages/AdminProductFormPage'
import AdminProductsPage from './pages/AdminProductsPage'
import AppointmentsPage from './pages/AppointmentsPage'
import CartPage from './pages/CartPage'
import CheckoutPage from './pages/CheckoutPage'
import LoginPage from './pages/LoginPage'
import NotFoundPage from './pages/NotFoundPage'
import OrderConfirmationPage from './pages/OrderConfirmationPage'
import OrderDetailsPage from './pages/OrderDetailsPage'
import OrdersPage from './pages/OrdersPage'
import ProductDetailPage from './pages/ProductDetailPage'
import ProductsPage from './pages/ProductsPage'
import RegisterPage from './pages/RegisterPage'
import RentalsPage from './pages/RentalsPage'
import { isNotFound } from './utils/errors'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      networkMode: 'always', // when offline, fail and say so instead of waiting silently
      refetchOnWindowFocus: false,
      retry: (failures, error) => failures < 1 && !isNotFound(error),
      staleTime: 5 * 60 * 1000,
    },
  },
})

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
                  <Routes>
                    <Route path="/" element={<ProductsPage />} />
                    <Route path="/products" element={<ProductsPage />} />
                    <Route path="/products/:id" element={<ProductDetailPage />} />
                    <Route path="/cart" element={<CartPage />} />
                    <Route path="/login" element={<LoginPage />} />
                    <Route path="/register" element={<RegisterPage />} />
                    <Route path="/rentals" element={<RentalsPage />} />
                    <Route path="/appointments" element={<AppointmentsPage />} />
                    <Route path="/about" element={<AboutPage />} />

                    <Route element={<ProtectedRoute />}>
                      <Route path="/checkout" element={<CheckoutPage />} />
                      <Route path="/order-confirmation/:id" element={<OrderConfirmationPage />} />
                      <Route path="/orders" element={<OrdersPage />} />
                      <Route path="/orders/:id" element={<OrderDetailsPage />} />
                    </Route>

                    <Route element={<ProtectedRoute adminOnly />}>
                      <Route path="/admin/products" element={<AdminProductsPage />} />
                      <Route path="/admin/products/new" element={<AdminProductCreatePage />} />
                      <Route path="/admin/products/:id/edit" element={<AdminProductEditPage />} />
                    </Route>

                    <Route path="*" element={<NotFoundPage />} />
                  </Routes>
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
