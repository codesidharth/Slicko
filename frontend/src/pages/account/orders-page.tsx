import { AccountPlaceholder } from '@/components/account/account-placeholder'
import { usePageTitle } from '@/lib/use-page-title'

export default function OrdersPage() {
  usePageTitle('Orders')

  return (
    <AccountPlaceholder
      eyebrow="Orders"
      title="No orders yet."
      body="Order history, tracking timelines, cancellations and returns will appear here once checkout goes live."
      module="Arrives with Module 4 · Checkout & orders"
    />
  )
}
