import { PackageOpen } from 'lucide-react'
import { Image } from '@/components/ui/image'
import { Link } from '@/lib/router'
import { formatPrice } from '@/lib/format'
import type { Product } from '@/types/catalog'

export function ProductCard({ product }: { product: Product }) {
  const image = product.images[0]
  const variant = product.variant
  const sellingPrice = variant ? Number(variant.selling_price) : null
  const mrp = variant ? Number(variant.mrp) : null

  const hasDiscount = sellingPrice !== null && mrp !== null && mrp > sellingPrice && mrp > 0
  const discount = hasDiscount ? Math.round(((mrp - sellingPrice) / mrp) * 100) : 0

  return (
    <Link
      href={`/products/${encodeURIComponent(product.slug)}`}
      className="group block min-w-0 rounded-xl outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-4"
      aria-label={`View ${product.name}`}
    >
      <article>
        <div className="relative aspect-[4/5] overflow-hidden rounded-xl bg-muted">
          {image ? (
            <Image
              src={image.url}
              alt={image.alt_text || product.name}
              fill
              className="object-cover transition-transform duration-500 group-hover:scale-105"
            />
          ) : (
            <div className="flex size-full items-center justify-center text-muted-foreground">
              <PackageOpen className="size-10" strokeWidth={1.2} />
            </div>
          )}

          {hasDiscount && (
            <span className="absolute top-3 left-3 rounded-full bg-background px-2.5 py-1 text-xs font-semibold text-foreground shadow-sm">
              {discount}% OFF
            </span>
          )}

          {variant && !variant.is_orderable && (
            <span className="absolute bottom-3 left-3 rounded-full bg-background/90 px-2.5 py-1 text-xs font-medium">
              Currently unavailable
            </span>
          )}
        </div>

        <div className="space-y-1.5 pt-3">
          <p className="text-xs text-muted-foreground">
            {product.category.name}
            {product.brand ? ` · ${product.brand.name}` : ''}
          </p>

          <h2 className="line-clamp-2 text-sm leading-5 font-medium transition-colors group-hover:text-primary">
            {product.name}
          </h2>

          <div className="flex flex-wrap items-center gap-2">
            {variant ? (
              <>
                <span className="text-sm font-semibold">{formatPrice(variant.selling_price)}</span>
                {hasDiscount && (
                  <span className="text-xs text-muted-foreground line-through">{formatPrice(variant.mrp)}</span>
                )}
              </>
            ) : (
              <span className="text-sm text-muted-foreground">Price unavailable</span>
            )}
          </div>

          {product.rating_count > 0 && (
            <p className="text-xs text-muted-foreground">
              ★ {Number(product.avg_rating).toFixed(1)} ({product.rating_count}{' '}
              {product.rating_count === 1 ? 'review' : 'reviews'})
            </p>
          )}
        </div>
      </article>
    </Link>
  )
}

export function ProductGridSkeleton({ count = 12 }: { count?: number }) {
  return (
    <div
      className="grid grid-cols-2 gap-x-4 gap-y-8 sm:grid-cols-3 xl:grid-cols-4"
      role="status"
      aria-label="Loading products"
    >
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="animate-pulse" aria-hidden="true">
          <div className="aspect-[4/5] rounded-xl bg-muted" />
          <div className="mt-3 h-3 w-1/3 rounded bg-muted" />
          <div className="mt-2 h-4 w-4/5 rounded bg-muted" />
          <div className="mt-3 h-4 w-1/2 rounded bg-muted" />
        </div>
      ))}
    </div>
  )
}
