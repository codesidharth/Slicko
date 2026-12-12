
import { useEffect, useState } from 'react'
import { Image } from '@/components/ui/image'
import { Link } from '@/lib/router'
import { ArrowUpRight, Baby, Shirt, Sparkles, Tag, type LucideIcon } from 'lucide-react'
import { Reveal } from '@/components/motion/reveal'
import { getCategories } from '@/lib/api/catalog-api'
import type { Category } from '@/types/catalog'

const fallbackIcons: Record<string, LucideIcon> = {
  fashion: Shirt,
  beauty: Sparkles,
  kids: Baby,
}

const fallbackGradients = [
  'bg-linear-to-br from-[#ff2d87]/20 via-[#ff6a13]/10 to-[#ffc400]/20',
  'bg-linear-to-br from-[#7a1fff]/15 via-[#ff2d87]/15 to-[#ff6a13]/15',
  'bg-linear-to-br from-[#0a8bff]/20 via-[#7a1fff]/10 to-[#ff2d87]/15',
]

export function CategoryTiles() {
  const [categories, setCategories] = useState<Category[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const [retryKey, setRetryKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    async function loadCategories() {
      setLoading(true)
      setError(false)

      try {
        const data = await getCategories(controller.signal)
        setCategories(data)
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') {
          return
        }

        setError(true)
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      }
    }

    loadCategories()

    return () => controller.abort()
  }, [retryKey])

  let fallbackIndex = 0

  return (
    <section
      aria-labelledby="categories-title"
      className="mx-auto max-w-7xl px-4 py-16 md:px-8 md:py-24"
    >
      <Reveal className="mb-10 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div className="flex flex-col gap-3">
          <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">
            Departments
          </p>

          <h2
            id="categories-title"
            className="max-w-lg text-3xl font-semibold tracking-tight text-balance text-foreground md:text-5xl"
          >
            Start with what you came for.
          </h2>
        </div>

        <Link
          href="/products"
          className="group inline-flex items-center gap-1.5 text-sm font-medium text-foreground"
        >
          View all departments
          <ArrowUpRight className="size-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden="true" />
        </Link>
      </Reveal>

      {loading && (
        <div
          className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
          aria-label="Loading departments"
          aria-busy="true"
        >
          {[1, 2, 3].map((item) => (
            <div
              key={item}
              className="aspect-[4/5] animate-pulse rounded-3xl bg-muted"
            />
          ))}
        </div>
      )}

      {!loading && error && (
        <div className="rounded-2xl border border-border p-8 text-center">
          <p className="font-medium text-foreground">
            We couldn't load departments.
          </p>
          <p className="mt-2 text-sm text-muted-foreground">
            Please check your connection and try again.
          </p>
          <button
            type="button"
            onClick={() => setRetryKey((current) => current + 1)}
            className="mt-4 rounded-full bg-primary px-5 py-2 text-sm font-medium text-primary-foreground"
          >
            Try again
          </button>
        </div>
      )}

      {!loading && !error && categories.length === 0 && (
        <p className="py-10 text-center text-sm text-muted-foreground">
          No departments are available yet.
        </p>
      )}

      {!loading && !error && categories.length > 0 && (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {categories.map((category, index) => {
            const image = category.image_url
            const Icon = fallbackIcons[category.slug] ?? Tag
            const gradient = image
              ? ''
              : fallbackGradients[
                  fallbackIndex++ % fallbackGradients.length
                ]

            return (
              <li key={category.id}>
                <Reveal delay={(index % 3) * 0.08}>
                  <Link
                    href={`/category/${category.slug}`}
                    className={`group relative flex aspect-[4/5] flex-col justify-end overflow-hidden rounded-3xl bg-muted focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary ${gradient}`}
                  >
                    {image ? (
                      <Image
                        src={image}
                        alt=""
                        fill
                        sizes="(min-width: 1024px) 33vw, (min-width: 640px) 50vw, 100vw"
                        className="object-cover transition-transform duration-[1200ms] ease-out group-hover:scale-105"
                      />
                    ) : (
                      <div
                        aria-hidden="true"
                        className="absolute inset-0 flex items-center justify-center"
                      >
                        <Icon
                          strokeWidth={1.1}
                          className="size-32 text-foreground/15 transition-transform duration-[1200ms] ease-out group-hover:scale-110 md:size-40"
                        />
                      </div>
                    )}

                    <div className="relative m-3 flex items-center justify-between gap-3 rounded-2xl bg-card/85 p-4 backdrop-blur-xl">
                      <div className="flex min-w-0 flex-col">
                        <span className="text-lg font-medium tracking-tight text-foreground">
                          {category.name}
                        </span>
                        <span className="text-sm text-muted-foreground">
                          {category.product_count} products
                        </span>
                      </div>

                      <span
                        aria-hidden="true"
                        className="flex size-9 shrink-0 items-center justify-center rounded-full border border-border text-foreground transition-colors duration-300 group-hover:border-primary group-hover:bg-primary group-hover:text-primary-foreground"
                      >
                        <ArrowUpRight className="size-4" />
                      </span>
                    </div>
                  </Link>
                </Reveal>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
