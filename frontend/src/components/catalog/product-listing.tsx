import { useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { PackageOpen, SlidersHorizontal, X } from 'lucide-react'

import { ApiErrorState } from '@/components/feedback/api-error-state'
import { CatalogPagination } from '@/components/catalog/catalog-pagination'
import { FilterPanel } from '@/components/catalog/filter-panel'
import { ProductCard, ProductGridSkeleton } from '@/components/catalog/product-card'
import { getBrands, getProducts } from '@/lib/api/catalog-api'
import { ApiError } from '@/lib/api/errors'
import { formatPrice } from '@/lib/format'
import { Link } from '@/lib/router'
import { flattenCategories, useCategories } from '@/lib/use-categories'
import type { CatalogBrand, ProductFilters, ProductListResponse, ProductSort } from '@/types/catalog'

const PAGE_SIZE = 12

const BASE_SORTS: { label: string; value: ProductSort }[] = [
  { label: 'Newest arrivals', value: 'newest' },
  { label: 'Price: low to high', value: 'price_asc' },
  { label: 'Price: high to low', value: 'price_desc' },
  { label: 'Most popular', value: 'popularity' },
  { label: 'Top rated', value: 'rating' },
]

const VALID_SORTS = new Set<string>([...BASE_SORTS.map((option) => option.value), 'relevance'])

export type ListingMode = 'all' | 'search' | 'category'

interface ProductListingProps {
  /**
   * all      - every product (/products)
   * search   - products matching ?q= (/search)
   * category - products in `categorySlug` and its subcategories (/category/:slug)
   */
  mode: ListingMode
  categorySlug?: string
}

function cleanPrice(value: string | null): string {
  if (value === null || value.trim() === '') return ''
  const amount = Number(value)
  return Number.isFinite(amount) && amount >= 0 ? String(amount) : ''
}

/**
 * Product grid with search, category, brand, price, sort and pagination.
 * All filter state lives in the URL query string, so refresh, back/forward and
 * shared links behave correctly. Changing any filter resets to page 1.
 */
export function ProductListing({ mode, categorySlug }: ProductListingProps) {
  const [params, setParams] = useSearchParams()
  const { categories } = useCategories()
  const topRef = useRef<HTMLDivElement>(null)
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [retryKey, setRetryKey] = useState(0)

  // ---- Read filters from the URL --------------------------------------------------
  const q = mode === 'category' ? '' : (params.get('q') ?? '').trim().slice(0, 120)
  const category = mode === 'category' ? (categorySlug ?? '') : (params.get('category') ?? '')
  const brand = params.get('brand') ?? ''
  const minPrice = cleanPrice(params.get('min_price'))
  const maxPrice = cleanPrice(params.get('max_price'))
  const pageParam = Number(params.get('page'))
  const page = Number.isInteger(pageParam) && pageParam >= 1 ? pageParam : 1

  const defaultSort: ProductSort = q ? 'relevance' : 'newest'
  const sortParam = params.get('sort') ?? ''
  const sort: ProductSort =
    VALID_SORTS.has(sortParam) && (sortParam !== 'relevance' || q) ? (sortParam as ProductSort) : defaultSort

  const sortOptions = q ? [{ label: 'Most relevant', value: 'relevance' as ProductSort }, ...BASE_SORTS] : BASE_SORTS

  // ---- Load products --------------------------------------------------------------
  const requestKey = [q, category, brand, minPrice, maxPrice, sort, page, retryKey].join('|')
  const [result, setResult] = useState<{ key: string; data: ProductListResponse | null; error: unknown }>({
    key: '',
    data: null,
    error: null,
  })
  const loading = result.key !== requestKey

  useEffect(() => {
    const controller = new AbortController()
    const filters: ProductFilters = { page, page_size: PAGE_SIZE, sort }
    if (q) filters.search = q
    if (category) filters.category = category
    if (brand) filters.brand = brand
    if (minPrice !== '') filters.min_price = Number(minPrice)
    if (maxPrice !== '') filters.max_price = Number(maxPrice)

    getProducts(filters, controller.signal)
      .then((data) => setResult({ key: requestKey, data, error: null }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        setResult({ key: requestKey, data: null, error })
      })

    return () => controller.abort()
  }, [requestKey, q, category, brand, minPrice, maxPrice, sort, page])

  // ---- Load brands for the current category + search scope -----------------------------------
  const [brandState, setBrandState] = useState<{ scope: string | null; brands: CatalogBrand[] }>({
    scope: null,
    brands: [],
  })

  const brandScope = `${category}|${q}`

  useEffect(() => {
    const controller = new AbortController()
    getBrands({ category: category || undefined, search: q || undefined }, controller.signal)
      .then((brands) => setBrandState({ scope: brandScope, brands }))
      .catch(() => {
        // The brand filter is an enhancement; hide it if the list can't load.
        if (!controller.signal.aborted) setBrandState({ scope: brandScope, brands: [] })
      })
    return () => controller.abort()
  }, [brandScope, category, q])

  const brands = brandState.scope === brandScope ? brandState.brands : []
  const brandName = brands.find((item) => item.slug === brand)?.name ?? brand

  // ---- URL updates ------------------------------------------------------------------
  function update(patch: Record<string, string | undefined>, replace = false) {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(patch)) {
      if (value === undefined || value === '') next.delete(key)
      else next.set(key, value)
    }
    if (!('page' in patch)) next.delete('page') // any filter change goes back to page 1
    setParams(next, { replace })
  }

  function clearAll() {
    const next = new URLSearchParams()
    if (mode === 'search' && q) next.set('q', q)
    setParams(next)
  }

  function changePage(nextPage: number) {
    update({ page: nextPage > 1 ? String(nextPage) : undefined })
    topRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  // If the page in the URL is past the last page (stale link), jump to the last one.
  const data = loading ? null : result.data
  const totalPages = data?.total_pages ?? 0
  useEffect(() => {
    if (data && totalPages > 0 && page > totalPages) {
      const next = new URLSearchParams(params)
      if (totalPages > 1) next.set('page', String(totalPages))
      else next.delete('page')
      setParams(next, { replace: true })
    }
  }, [data, totalPages, page, params, setParams])

  // ---- Derived UI state -------------------------------------------------------------
  const categoryOptions = useMemo(() => flattenCategories(categories), [categories])
  const categoryName = categoryOptions.find((item) => item.slug === category)?.name ?? category

  const chips: { key: string; label: string; onRemove: () => void }[] = []
  if (mode === 'all' && q) chips.push({ key: 'q', label: `“${q}”`, onRemove: () => update({ q: undefined }) })
  if (mode !== 'category' && category) {
    chips.push({ key: 'category', label: categoryName, onRemove: () => update({ category: undefined, brand: undefined }) })
  }
  if (brand) chips.push({ key: 'brand', label: brandName, onRemove: () => update({ brand: undefined }) })
  if (minPrice || maxPrice) {
    const label =
      minPrice && maxPrice
        ? `${formatPrice(minPrice)} – ${formatPrice(maxPrice)}`
        : minPrice
          ? `From ${formatPrice(minPrice)}`
          : `Up to ${formatPrice(maxPrice)}`
    chips.push({ key: 'price', label, onRemove: () => update({ min_price: undefined, max_price: undefined }) })
  }

  const panel = (
    <FilterPanel
      showCategory={mode !== 'category'}
      categories={categoryOptions}
      category={category}
      onCategoryChange={(slug) => update({ category: slug || undefined, brand: undefined })}
      brands={brands}
      brand={brand}
      onBrandChange={(slug) => update({ brand: slug || undefined })}
      minPrice={minPrice}
      maxPrice={maxPrice}
      onPriceChange={(min, max) => update({ min_price: min || undefined, max_price: max || undefined })}
    />
  )

  const apiError = result.error instanceof ApiError ? result.error : null
  const badFilter = !loading && apiError !== null && (apiError.status === 400 || apiError.status === 404)

  return (
    <div ref={topRef} className="grid scroll-mt-28 gap-8 lg:grid-cols-[250px_minmax(0,1fr)] lg:gap-12">
      {/* Filters */}
      <aside aria-label="Filters">
        <button
          type="button"
          onClick={() => setFiltersOpen((open) => !open)}
          aria-expanded={filtersOpen}
          aria-controls="catalog-filters"
          className="flex h-10 w-full items-center justify-center gap-2 rounded-lg border border-input text-sm font-medium lg:hidden"
        >
          <SlidersHorizontal className="size-4" aria-hidden="true" />
          {filtersOpen ? 'Hide filters' : 'Filters'}
          {chips.length > 0 && (
            <span className="rounded-full bg-primary px-2 py-0.5 text-xs text-primary-foreground">{chips.length}</span>
          )}
        </button>
        <div id="catalog-filters" className={filtersOpen ? 'mt-5 block' : 'hidden lg:block'}>
          {panel}
        </div>
      </aside>

      {/* Results */}
      <div className="min-w-0">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <p aria-live="polite" className="text-sm text-muted-foreground">
            {data ? `${data.count} ${data.count === 1 ? 'product' : 'products'}` : '\u00A0'}
          </p>
          <div className="flex items-center gap-2">
            <label htmlFor="catalog-sort" className="text-sm text-muted-foreground">
              Sort by
            </label>
            <select
              id="catalog-sort"
              value={sort}
              onChange={(event) =>
                update({ sort: event.target.value === defaultSort ? undefined : event.target.value })
              }
              className="h-10 rounded-lg border border-input bg-background px-3 text-sm outline-none focus:border-ring"
            >
              {sortOptions.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {chips.length > 0 && (
          <div className="mb-6 flex flex-wrap items-center gap-2">
            {chips.map((chip) => (
              <button
                key={chip.key}
                type="button"
                onClick={chip.onRemove}
                aria-label={`Remove filter: ${chip.label}`}
                className="inline-flex h-8 items-center gap-1.5 rounded-full border border-border bg-card px-3 text-xs font-medium transition-colors hover:bg-muted"
              >
                {chip.label}
                <X className="size-3" aria-hidden="true" />
              </button>
            ))}
            <button type="button" onClick={clearAll} className="text-xs font-medium underline underline-offset-4">
              Clear all
            </button>
          </div>
        )}

        {loading ? (
          <ProductGridSkeleton count={PAGE_SIZE} />
        ) : badFilter ? (
          <div role="alert" className="flex flex-col items-start gap-4 rounded-3xl border border-dashed border-input bg-card p-8">
            <h2 className="text-lg font-medium">Those filters aren&apos;t available</h2>
            <p className="max-w-md text-sm leading-relaxed text-muted-foreground">
              {apiError?.message ?? 'A brand or category in this link no longer exists.'} Clear your filters to see products again.
            </p>
            <button
              type="button"
              onClick={clearAll}
              className="inline-flex h-10 items-center rounded-full bg-primary px-5 text-sm font-medium text-primary-foreground"
            >
              Clear filters
            </button>
          </div>
        ) : result.error ? (
          <ApiErrorState error={result.error} onRetry={() => setRetryKey((value) => value + 1)} />
        ) : data && data.results.length > 0 ? (
          <>
            <ul className="grid grid-cols-2 gap-x-4 gap-y-9 sm:grid-cols-3 xl:grid-cols-4">
              {data.results.map((product) => (
                <li key={product.public_id} className="min-w-0">
                  <ProductCard product={product} />
                </li>
              ))}
            </ul>
            <CatalogPagination page={data.page} totalPages={data.total_pages} onChange={changePage} />
          </>
        ) : data && totalPages > 0 && page > totalPages ? (
          <ProductGridSkeleton count={PAGE_SIZE} />
        ) : (
          <div className="flex min-h-72 flex-col items-center justify-center rounded-3xl border border-dashed border-border px-6 text-center">
            <PackageOpen className="mb-4 size-10 text-muted-foreground" strokeWidth={1.2} aria-hidden="true" />
            <h2 className="text-lg font-semibold">
              {q ? `No products match “${q}”` : 'No products found'}
            </h2>
            <p className="mt-2 max-w-md text-sm leading-relaxed text-muted-foreground">
              {chips.length > 0
                ? 'Try removing a filter or widening your price range.'
                : q
                  ? 'Check the spelling or try a more general word.'
                  : 'There are no products here yet. Please check back soon.'}
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-3">
              {chips.length > 0 && (
                <button
                  type="button"
                  onClick={clearAll}
                  className="inline-flex h-10 items-center rounded-full bg-primary px-5 text-sm font-medium text-primary-foreground"
                >
                  Clear filters
                </button>
              )}
              {mode !== 'all' && (
                <Link
                  href="/products"
                  className="inline-flex h-10 items-center rounded-full border border-border px-5 text-sm font-medium hover:bg-muted"
                >
                  Browse all products
                </Link>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
