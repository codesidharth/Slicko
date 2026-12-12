
import { Link, usePathname, useRouter, useSearchParams } from '@/lib/router'
import { useEffect, useState } from 'react'
import { Heart, Menu, Search, ShoppingBag } from 'lucide-react'
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { useCategories } from '@/lib/use-categories'
import { cn } from '@/lib/utils'
import { AccountMenu } from './account-menu'
import { Logo } from './logo'

function SearchForm({ className, onSubmitted }: { className?: string; onSubmitted?: () => void }) {
  const router = useRouter()
  const pathname = usePathname()
  const searchParams = useSearchParams()

  // Keep the box in sync with the URL on /search (refresh, back/forward, links).
  const urlQuery = pathname === '/search' ? (searchParams.get('q') ?? '') : ''
  const [query, setQuery] = useState(urlQuery)
  const [syncedQuery, setSyncedQuery] = useState(urlQuery)
  if (syncedQuery !== urlQuery) {
    setSyncedQuery(urlQuery)
    setQuery(urlQuery)
  }

  return (
    <form
      role="search"
      className={cn('relative', className)}
      onSubmit={(event) => {
        event.preventDefault()
        const q = query.trim().slice(0, 120)
        if (!q) return
        router.push(`/search?q=${encodeURIComponent(q)}`)
        onSubmitted?.()
      }}
    >
      <label htmlFor="site-search" className="sr-only">
        Search SLICKO
      </label>
      <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" />
      <input
        id="site-search"
        type="search"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder="Search products, brands and more"
        className="h-10 w-full rounded-full border border-border bg-card pr-4 pl-10 text-sm text-foreground outline-none transition-colors placeholder:text-muted-foreground focus-visible:border-primary focus-visible:ring-3 focus-visible:ring-primary/15"
      />
    </form>
  )
}

export function StoreHeader() {
  const pathname = usePathname()
  const [scrolled, setScrolled] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const { categories } = useCategories()

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  return (
    <header
      className={cn(
        'sticky top-0 z-40 border-b transition-[background-color,border-color,box-shadow] duration-300',
        scrolled
          ? 'border-border bg-background/85 shadow-[0_1px_0_0_var(--border)] backdrop-blur-xl'
          : 'border-transparent bg-background',
      )}
    >
      <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4 md:px-8">
        <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
          <SheetTrigger
            render={
              <button
                type="button"
                aria-label="Open menu"
                className="-ml-2 flex size-10 items-center justify-center rounded-full text-foreground hover:bg-muted lg:hidden"
              />
            }
          >
            <Menu className="size-5" aria-hidden="true" />
          </SheetTrigger>
          <SheetContent side="left" className="w-[86vw] max-w-sm bg-background p-0">
            <SheetHeader className="border-b border-border p-5">
              <SheetTitle className="text-left">
                <span className="sr-only">Menu</span>
                <Logo />
              </SheetTitle>
            </SheetHeader>
            <div className="flex flex-col gap-6 p-5">
              <SearchForm onSubmitted={() => setMenuOpen(false)} />
              <nav aria-label="Categories">
                <p className="mb-2 font-mono text-xs tracking-widest text-muted-foreground uppercase">Shop</p>
                <ul className="flex flex-col">
                  {categories.map((category) => (
                    <li key={category.slug}>
                      <Link
                        href={`/category/${category.slug}`}
                        onClick={() => setMenuOpen(false)}
                        className="flex items-center justify-between border-b border-border py-3.5 text-lg font-medium tracking-tight text-foreground"
                      >
                        {category.name}
                        <span className="text-sm font-normal text-muted-foreground">{category.product_count}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </nav>
            </div>
          </SheetContent>
        </Sheet>

        <Logo />

        <SearchForm className="mx-auto hidden w-full max-w-md md:block" />

        <div className="ml-auto flex items-center gap-1 md:ml-0">
          <Link
            href="/search"
            aria-label="Search"
            className="flex size-10 items-center justify-center rounded-full text-foreground hover:bg-muted md:hidden"
          >
            <Search className="size-5" aria-hidden="true" />
          </Link>
          <AccountMenu />
          <Link
            href="/account/wishlist"
            aria-label="Wishlist"
            className="hidden size-10 items-center justify-center rounded-full text-foreground hover:bg-muted sm:flex"
          >
            <Heart className="size-5" aria-hidden="true" />
          </Link>
          <Link
            href="/cart"
            aria-label="Cart, 0 items"
            className="relative flex size-10 items-center justify-center rounded-full text-foreground hover:bg-muted"
          >
            <ShoppingBag className="size-5" aria-hidden="true" />
          </Link>
        </div>
      </div>

      <nav aria-label="Categories" className="mx-auto hidden h-11 max-w-7xl items-center gap-7 px-8 lg:flex">
        {categories.map((category) => {
          const href = `/category/${category.slug}`
          const active = pathname === href || pathname.startsWith(`${href}/`)
          return (
            <Link
              key={category.slug}
              href={href}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'relative py-2 text-sm text-muted-foreground transition-colors hover:text-foreground',
                'after:absolute after:inset-x-0 after:-bottom-px after:h-px after:origin-left after:scale-x-0 after:bg-foreground after:transition-transform after:duration-300 hover:after:scale-x-100',
                active && 'text-foreground after:scale-x-100',
              )}
            >
              {category.name}
            </Link>
          )
        })}
        <Link href="/help" className="ml-auto text-sm text-muted-foreground transition-colors hover:text-foreground">
          Help
        </Link>
      </nav>
    </header>
  )
}
