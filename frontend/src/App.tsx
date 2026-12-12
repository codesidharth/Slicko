
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { ScrollToTop } from '@/components/layout/scroll-to-top'
import { Toaster } from '@/components/ui/sonner'
import { AuthProvider } from '@/context/auth-context'
import AccountLayout from '@/layouts/account-layout'
import StoreLayout from '@/layouts/store-layout'
import ForgotPasswordPage from '@/pages/auth/forgot-password-page'
import LoginPage from '@/pages/auth/login-page'
import RegisterPage from '@/pages/auth/register-page'
import ResetPasswordPage from '@/pages/auth/reset-password-page'
import NotFoundPage from '@/pages/not-found-page'
import AccountAddressesPage from '@/pages/account/addresses-page'
import AccountOrdersPage from '@/pages/account/orders-page'
import AccountOverviewPage from '@/pages/account/overview-page'
import AccountProfilePage from '@/pages/account/profile-page'
import AccountSecurityPage from '@/pages/account/security-page'
import AccountWishlistPage from '@/pages/account/wishlist-page'
import CartPage from '@/pages/store/cart-page'
import CategoryPage from '@/pages/store/category-page'
import HelpPage from '@/pages/store/help-page'
import HomePage from '@/pages/store/home-page'
import PrivacyPage from '@/pages/store/privacy-page'
import ProductsPage from '@/pages/store/products-page'
import ProductDetailPage from '@/pages/store/product-detail-page'
import SearchPage from '@/pages/store/search-page'
import TermsPage from '@/pages/store/terms-page'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ScrollToTop />
        <Toaster position="top-center" closeButton />

        <Routes>
          {/* Auth screens */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />

          {/* Storefront */}
          <Route element={<StoreLayout />}>
            <Route index element={<HomePage />} />

            {/* Product catalogue */}
            <Route path="products" element={<ProductsPage />} />

            {/* Individual product details */}
            <Route
              path="products/:slug"
              element={<ProductDetailPage />}
            />

            <Route path="category/:slug" element={<CategoryPage />} />
            <Route path="search" element={<SearchPage />} />
            <Route path="cart" element={<CartPage />} />
            <Route path="help" element={<HelpPage />} />
            <Route path="privacy" element={<PrivacyPage />} />
            <Route path="terms" element={<TermsPage />} />

            {/* Signed-in area */}
            <Route path="account" element={<AccountLayout />}>
              <Route index element={<AccountOverviewPage />} />
              <Route path="profile" element={<AccountProfilePage />} />
              <Route path="addresses" element={<AccountAddressesPage />} />
              <Route path="security" element={<AccountSecurityPage />} />
              <Route path="orders" element={<AccountOrdersPage />} />
              <Route path="wishlist" element={<AccountWishlistPage />} />
            </Route>
          </Route>

          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
