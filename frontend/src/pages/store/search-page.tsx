import { useState } from 'react'
import { Search } from 'lucide-react'

import { ProductListing } from '@/components/catalog/product-listing'
import { useRouter, useSearchParams } from '@/lib/router'
import { Link } from '@/lib/router'
import { useCategories } from '@/lib/use-categories'
import { usePageTitle } from '@/lib/use-page-title'

/** Shown at /search with no query: a search box plus department shortcuts. */
function SearchStart() {
  const router = useRouter()
  const { categories } = useCategories()
  const [value, setValue] = useState('')

  return (
    <div className="mx-auto max-w-2xl py-6 text-center">
      <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">What are you looking for?</h1>
      <p className="mt-2 text-sm text-muted-foreground">Search by product name, brand or description.</p>

      <form
        role="search"
        className="relative mt-8"
        onSubmit={(event) => {
          event.preventDefault()
          const q = value.trim()
          if (q) router.push(`/search?q=${encodeURIComponent(q)}`)
        }}
      >
        <label htmlFor="search-start" className="sr-only">
          Search SLICKO
        </label>
        <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-4 size-5 -translate-y-1/2 text-muted-foreground" />
        <input
          id="search-start"
          type="search"
          autoFocus
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="Search products, brands and more"
          className="h-14 w-full rounded-full border border-border bg-card pr-32 pl-12 text-base outline-none focus-visible:border-primary focus-visible:ring-3 focus-visible:ring-primary/15"
        />
        <button
          type="submit"
          className="absolute top-1/2 right-2 h-10 -translate-y-1/2 rounded-full bg-primary px-6 text-sm font-medium text-primary-foreground"
        >
          Search
        </button>
      </form>

      {categories.length > 0 && (
        <div className="mt-10">
          <p className="mb-3 font-mono text-xs tracking-widest text-muted-foreground uppercase">Or browse a department</p>
          <ul className="flex flex-wrap justify-center gap-2">
            {categories.map((category) => (
              <li key={category.id}>
                <Link
                  href={`/category/${category.slug}`}
                  className="inline-flex h-10 items-center rounded-full border border-border bg-card px-5 text-sm font-medium transition-colors hover:bg-muted"
                >
                  {category.name}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

export default function SearchPage() {
  const q = (useSearchParams().get('q') ?? '').trim().slice(0, 120)
  usePageTitle(q ? `Search: ${q}` : 'Search')

  return (
    <section className="mx-auto w-full max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      {q ? (
        <>
          <div className="mb-8 space-y-2">
            <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">Search results</p>
            <h1 className="text-3xl font-semibold tracking-tight break-words sm:text-4xl">Results for “{q}”</h1>
          </div>
          <ProductListing mode="search" />
        </>
      ) : (
        <SearchStart />
      )}
    </section>
  )
}
