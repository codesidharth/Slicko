import { AccountPlaceholder } from '@/components/account/account-placeholder'
import { usePageTitle } from '@/lib/use-page-title'

export default function WishlistPage() {
  usePageTitle('Wishlist')

  return (
    <AccountPlaceholder
      eyebrow="Wishlist"
      title="Nothing saved yet."
      body="Tap the heart on any product to save it here, then move it to your cart when you're ready."
      module="Arrives with Module 3 · Cart & wishlist"
    />
  )
}
