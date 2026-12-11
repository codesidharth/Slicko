import { ModulePending } from '@/components/feedback/module-pending'
import { usePageTitle } from '@/lib/use-page-title'

export default function CartPage() {
  usePageTitle('Cart')

  return (
    <ModulePending
      eyebrow="Your cart"
      title="Your cart is empty."
      description="Saving items, quantities and coupons arrives with the cart release. Your cart will sync to your account across web and mobile."
      module="Arrives with Module 3 · Cart & wishlist"
      action={{ href: '/products', label: 'Continue shopping' }}
    />
  )
}
