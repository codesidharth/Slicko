import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'

import { ProductListing } from '@/components/catalog/product-listing'
import { ApiErrorState } from '@/components/feedback/api-error-state'
import { getCategory } from '@/lib/api/catalog-api'
import { ApiError } from '@/lib/api/errors'
import { Link } from '@/lib/router'
import { usePageTitle } from '@/lib/use-page-title'
import NotFoundPage from '@/pages/not-found-page'
import type { CategoryDetail } from '@/types/catalog'

interface CategoryState {
  slug: string
  category: CategoryDetail | null
  error: unknown
}

export default function CategoryPage() {
  const { slug = '' } = useParams<{ slug: string }>()
  const [state, setState] = useState<CategoryState>({ slug: '', category: null, error: null })
  const [retryKey, setRetryKey] = useState(0)

  const loading = state.slug !== `${slug}|${retryKey}`
  const category = loading ? null : state.category
  usePageTitle(category?.name ?? 'Category')

  useEffect(() => {
    const controller = new AbortController()
    const key = `${slug}|${retryKey}`

    getCategory(slug, controller.signal)
      .then((data) => setState({ slug: key, category: data, error: null }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        setState({ slug: key, category: null, error })
      })

    return () => controller.abort()
  }, [slug, retryKey])

  if (!loading && state.error instanceof ApiError && state.error.isNotFound) return <NotFoundPage />

  if (!loading && state.error) {
    return (
      <section className="mx-auto w-full max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <ApiErrorState error={state.error} onRetry={() => setRetryKey((value) => value + 1)} />
      </section>
    )
  }

  if (loading || !category) {
    return (
      <section className="mx-auto w-full max-w-7xl px-4 py-10 sm:px-6 lg:px-8" role="status" aria-label="Loading category">
        <div className="animate-pulse space-y-4" aria-hidden="true">
          <div className="h-3 w-48 rounded bg-muted" />
          <div className="h-10 w-72 rounded bg-muted" />
          <div className="h-4 w-96 max-w-full rounded bg-muted" />
        </div>
      </section>
    )
  }

  return (
    <section className="mx-auto w-full max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <nav aria-label="Breadcrumb" className="mb-5">
        <ol className="flex flex-wrap items-center gap-1.5 text-sm text-muted-foreground">
          <li>
            <Link href="/" className="hover:text-foreground">
              Home
            </Link>
          </li>
          {category.breadcrumbs.map((crumb) => (
            <li key={crumb.id} className="flex items-center gap-1.5">
              <ChevronRight className="size-3.5" aria-hidden="true" />
              <Link href={`/category/${crumb.slug}`} className="hover:text-foreground">
                {crumb.name}
              </Link>
            </li>
          ))}
          <li className="flex items-center gap-1.5">
            <ChevronRight className="size-3.5" aria-hidden="true" />
            <span aria-current="page" className="font-medium text-foreground">
              {category.name}
            </span>
          </li>
        </ol>
      </nav>

      <div className="mb-8 space-y-2">
        <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">
          {category.depth === 0 ? 'Department' : 'Category'}
        </p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{category.name}</h1>
        {category.description && (
          <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">{category.description}</p>
        )}
      </div>

      {category.children.length > 0 && (
        <nav aria-label="Subcategories" className="mb-8">
          <ul className="flex flex-wrap gap-2">
            {category.children.map((child) => (
              <li key={child.id}>
                <Link
                  href={`/category/${child.slug}`}
                  className="inline-flex h-10 items-center gap-2 rounded-full border border-border bg-card px-5 text-sm font-medium transition-colors hover:bg-muted"
                >
                  {child.name}
                  <span className="text-xs font-normal text-muted-foreground">{child.product_count}</span>
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      )}

      <ProductListing mode="category" categorySlug={category.slug} />
    </section>
  )
}
