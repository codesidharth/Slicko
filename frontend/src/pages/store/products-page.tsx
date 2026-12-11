import { ModulePending } from '@/components/feedback/module-pending'
import { usePageTitle } from '@/lib/use-page-title'

export default function ProductsPage() {
  usePageTitle('All products')

  return (
    <ModulePending
      eyebrow="Catalog"
      title="The store shelves are being stocked."
      description="Browsing, filters and product pages open with the catalog release. Create your account now and your details will be ready when it does."
      module="Arrives with Module 2 · Catalog & search"
      action={{ href: '/register', label: 'Create your account' }}
    />
  )
}
