import { ProductListing } from '@/components/catalog/product-listing'
import { usePageTitle } from '@/lib/use-page-title'

export default function ProductsPage() {
  usePageTitle('All products')

  return (
    <section className="mx-auto w-full max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="mb-8 space-y-2">
        <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">The Slicko collection</p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">All products</h1>
        <p className="text-sm text-muted-foreground">Discover products across all departments.</p>
      </div>

      <ProductListing mode="all" />
    </section>
  )
}
