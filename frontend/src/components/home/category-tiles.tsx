import { Image } from '@/components/ui/image'
import { Link } from '@/lib/router'
import { ArrowUpRight, Baby, Shirt, Sparkles, Tag, type LucideIcon } from 'lucide-react'
import { Reveal } from '@/components/motion/reveal'
import { categoryFixtures } from '@/lib/fixtures'

/**
 * Departments without a photo (`image` missing in lib/fixtures.ts) get a branded
 * gradient tile with an icon, so every department appears as a card.
 * Add a photo by setting `image` for that slug in lib/fixtures.ts.
 */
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
  let fallbackIndex = 0

  return (
    <section aria-labelledby="categories-title" className="mx-auto max-w-7xl px-4 py-16 md:px-8 md:py-24">
      <Reveal className="mb-10 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div className="flex flex-col gap-3">
          <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">Departments</p>
          <h2 id="categories-title" className="max-w-lg text-3xl font-semibold tracking-tight text-balance text-foreground md:text-5xl">
            Start with what you came for.
          </h2>
        </div>
        <Link href="/products" className="group inline-flex items-center gap-1.5 text-sm font-medium text-foreground">
          View all departments
          <ArrowUpRight className="size-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden="true" />
        </Link>
      </Reveal>

      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {categoryFixtures.map((category, index) => {
          const image = category.image
          const Icon = fallbackIcons[category.slug] ?? Tag
          const gradient = image ? '' : fallbackGradients[fallbackIndex++ % fallbackGradients.length]

          return (
            <li key={category.slug}>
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
                    <div aria-hidden="true" className="absolute inset-0 flex items-center justify-center">
                      <Icon
                        strokeWidth={1.1}
                        className="size-32 text-foreground/15 transition-transform duration-[1200ms] ease-out group-hover:scale-110 md:size-40"
                      />
                    </div>
                  )}
                  <div className="relative m-3 flex items-center justify-between gap-3 rounded-2xl bg-card/85 p-4 backdrop-blur-xl">
                    <div className="flex flex-col">
                      <span className="text-lg font-medium tracking-tight text-foreground">{category.name}</span>
                      <span className="text-sm text-muted-foreground">{category.blurb}</span>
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
    </section>
  )
}
