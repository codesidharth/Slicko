
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Check,
  ChevronLeft,
  ChevronRight,
  PackageOpen,
  ShieldCheck,
  Truck,
} from 'lucide-react'

import { Image } from '@/components/ui/image'
import { getProduct } from '@/lib/api/catalog-api'
import { formatPrice } from '@/lib/format'
import { usePageTitle } from '@/lib/use-page-title'
import type { ProductDetail, ProductVariantDetail } from '@/types/catalog'

function getVariantLabel(variant: ProductVariantDetail): string {
  if (variant.name) return variant.name

  if (variant.attributes.length > 0) {
    return variant.attributes
      .map((attribute) => `${attribute.name}: ${attribute.value}`)
      .join(' / ')
  }

  return 'Standard'
}

function ProductDetailPage() {
  const { slug } = useParams<{ slug: string }>()

  const [retryKey, setRetryKey] = useState(0)
  const requestKey = `${slug ?? ''}|${retryKey}`

  // Result of the latest request; it only counts if it belongs to the current slug.
  const [result, setResult] = useState<{ key: string; product: ProductDetail | null; error: string }>({
    key: '',
    product: null,
    error: '',
  })
  const current = result.key === requestKey
  const loading = Boolean(slug) && !current
  const product = current ? result.product : null
  const error = !slug ? 'Product URL is invalid.' : current ? result.error : ''

  // Selected variant / photo are remembered per product, so opening another product resets them.
  const [selection, setSelection] = useState({ key: '', variantId: null as string | null, mediaIndex: 0 })
  const activeSelection = selection.key === requestKey ? selection : { key: requestKey, variantId: null, mediaIndex: 0 }
  const selectedVariantId = activeSelection.variantId
  const selectedMediaIndex = activeSelection.mediaIndex

  function setSelectedVariantId(variantId: string | null) {
    setSelection({ ...activeSelection, variantId })
  }

  function setSelectedMediaIndex(next: number | ((index: number) => number)) {
    setSelection((previous) => {
      const base = previous.key === requestKey ? previous : activeSelection
      return { ...base, mediaIndex: typeof next === 'function' ? next(base.mediaIndex) : next }
    })
  }

  usePageTitle(product?.name ?? 'Product details')

  useEffect(() => {
    if (!slug) return

    const controller = new AbortController()

    getProduct(slug, controller.signal)
      .then((data) => setResult({ key: requestKey, product: data, error: '' }))
      .catch((err: unknown) => {
        if (controller.signal.aborted) return
        setResult({
          key: requestKey,
          product: null,
          error: err instanceof Error ? err.message : 'Unable to load this product.',
        })
      })

    return () => controller.abort()
  }, [slug, requestKey])

  if (loading) {
    return (
      <section className="mx-auto grid max-w-7xl gap-8 px-4 py-12 md:grid-cols-2 sm:px-6 lg:px-8">
        <div className="aspect-square animate-pulse rounded-xl bg-muted" />
        <div className="space-y-5">
          <div className="h-4 w-1/3 animate-pulse rounded bg-muted" />
          <div className="h-8 w-3/4 animate-pulse rounded bg-muted" />
          <div className="h-6 w-1/2 animate-pulse rounded bg-muted" />
          <div className="h-24 animate-pulse rounded bg-muted" />
        </div>
      </section>
    )
  }

  if (error || !product) {
    return (
      <section className="mx-auto flex min-h-[55vh] max-w-xl flex-col items-center justify-center px-4 text-center">
        <PackageOpen className="mb-4 size-12 text-muted-foreground" />
        <h1 className="text-2xl font-semibold">Product unavailable</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {error || 'We could not find this product.'}
        </p>

        {error && slug && (
          <button
            type="button"
            onClick={() => setRetryKey((current) => current + 1)}
            className="mt-5 rounded-lg bg-primary px-5 py-2.5 text-sm font-medium text-primary-foreground"
          >
            Try again
          </button>
        )}

        <Link
          to="/products"
          className="mt-5 text-sm font-medium underline underline-offset-4"
        >
          Back to products
        </Link>
      </section>
    )
  }

  const selectedVariant =
    product.variants.find(
      (variant) => variant.public_id === selectedVariantId,
    ) ??
    product.variants.find((variant) => variant.is_default) ??
    product.variants[0] ??
    null

  const sellingPrice = selectedVariant
    ? Number(selectedVariant.selling_price)
    : null

  const mrp = selectedVariant ? Number(selectedVariant.mrp) : null

  const hasDiscount =
    sellingPrice !== null &&
    mrp !== null &&
    Number.isFinite(sellingPrice) &&
    Number.isFinite(mrp) &&
    mrp > sellingPrice &&
    mrp > 0

  const discount = hasDiscount
    ? Math.round(((mrp - sellingPrice) / mrp) * 100)
    : 0

  const media = product.media ?? []
  const selectedMedia = media[selectedMediaIndex] ?? null

  const specifications =
    product.specifications &&
    typeof product.specifications === 'object' &&
    !Array.isArray(product.specifications)
      ? Object.entries(product.specifications)
      : []

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <Link
        to="/products"
        className="mb-7 inline-flex items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="size-4" />
        Back to products
      </Link>

      <div className="grid gap-10 lg:grid-cols-2 lg:gap-14">
        {/* Product gallery */}
        <div className="min-w-0">
          <div className="relative aspect-square overflow-hidden rounded-2xl bg-muted">
            {selectedMedia?.media_type === 'video' ? (
              <video
                key={selectedMedia.url}
                src={selectedMedia.url}
                poster={selectedMedia.thumbnail_url ?? undefined}
                controls
                className="size-full object-contain"
              />
            ) : selectedMedia ? (
              <Image
                src={selectedMedia.url}
                alt={selectedMedia.alt_text || product.name}
                fill
                priority
                className="object-contain"
              />
            ) : (
              <div className="flex size-full items-center justify-center text-muted-foreground">
                <PackageOpen className="size-16" strokeWidth={1.2} />
              </div>
            )}

            {media.length > 1 && (
              <>
                <button
                  type="button"
                  aria-label="Previous product image"
                  onClick={() =>
                    setSelectedMediaIndex((current) =>
                      current === 0 ? media.length - 1 : current - 1,
                    )
                  }
                  className="absolute left-3 top-1/2 flex size-10 -translate-y-1/2 items-center justify-center rounded-full bg-background/90 shadow"
                >
                  <ChevronLeft className="size-5" />
                </button>

                <button
                  type="button"
                  aria-label="Next product image"
                  onClick={() =>
                    setSelectedMediaIndex((current) =>
                      (current + 1) % media.length,
                    )
                  }
                  className="absolute right-3 top-1/2 flex size-10 -translate-y-1/2 items-center justify-center rounded-full bg-background/90 shadow"
                >
                  <ChevronRight className="size-5" />
                </button>
              </>
            )}
          </div>

          {media.length > 1 && (
            <div className="mt-4 flex gap-3 overflow-x-auto pb-2">
              {media.map((item, index) => (
                <button
                  key={`${item.url}-${index}`}
                  type="button"
                  onClick={() => setSelectedMediaIndex(index)}
                  aria-label={`View product media ${index + 1}`}
                  aria-pressed={selectedMediaIndex === index}
                  className={`relative size-20 shrink-0 overflow-hidden rounded-lg border-2 bg-muted ${
                    selectedMediaIndex === index
                      ? 'border-primary'
                      : 'border-transparent'
                  }`}
                >
                  {item.thumbnail_url || item.media_type === 'image' ? (
                    <Image
                      src={item.thumbnail_url || item.url}
                      alt={item.alt_text || product.name}
                      fill
                      className="object-cover"
                    />
                  ) : (
                    <span className="flex size-full items-center justify-center text-xs">
                      Video
                    </span>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Product information */}
        <div className="space-y-6">
          <div>
            <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <Link
                to={`/category/${product.category.slug}`}
                className="hover:text-foreground"
              >
                {product.category.name}
              </Link>

              {product.brand && (
                <>
                  <span>·</span>
                  <span>{product.brand.name}</span>
                </>
              )}
            </div>

            <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
              {product.name}
            </h1>

            {product.rating_count > 0 && (
              <p className="mt-3 text-sm text-muted-foreground">
                <span className="font-semibold text-foreground">
                  ★ {Number(product.avg_rating).toFixed(1)}
                </span>
                {' '}({product.rating_count} {product.rating_count === 1 ? 'review' : 'reviews'})
              </p>
            )}

            {product.short_description && (
              <p className="mt-4 text-sm leading-6 text-muted-foreground">
                {product.short_description}
              </p>
            )}
          </div>

          <div className="border-y border-border py-5">
            {selectedVariant ? (
              <>
                <div className="flex flex-wrap items-center gap-3">
                  <span className="text-3xl font-semibold">
                    {formatPrice(selectedVariant.selling_price)}
                  </span>

                  {hasDiscount && (
                    <>
                      <span className="text-base text-muted-foreground line-through">
                        {formatPrice(selectedVariant.mrp)}
                      </span>
                      <span className="rounded-full bg-muted px-2.5 py-1 text-xs font-semibold">
                        {discount}% OFF
                      </span>
                    </>
                  )}
                </div>

                <p className="mt-2 text-xs text-muted-foreground">
                  Inclusive of applicable taxes
                </p>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                Price unavailable
              </p>
            )}
          </div>

          {/* Variant selection */}
          {product.variants.length > 0 && (
            <div className="space-y-3">
              <h2 className="text-sm font-semibold">Choose a variant</h2>

              <div className="flex flex-wrap gap-2">
                {product.variants.map((variant) => {
                  const isSelected =
                    selectedVariant?.public_id === variant.public_id

                  return (
                    <button
                      key={variant.public_id}
                      type="button"
                      onClick={() => {
                        setSelectedVariantId(variant.public_id)
                        const own = media.findIndex(
                          (item) => item.variant_public_id === variant.public_id,
                        )
                        if (own >= 0) setSelectedMediaIndex(own)
                      }}
                      aria-pressed={isSelected}
                      className={`rounded-lg border px-4 py-2.5 text-sm transition-colors ${
                        isSelected
                          ? 'border-primary bg-primary/5 font-semibold'
                          : 'border-input hover:border-foreground'
                      }`}
                    >
                      {getVariantLabel(variant)}
                    </button>
                  )
                })}
              </div>
            </div>
          )}

          {/* Selected variant attributes */}
          {selectedVariant && selectedVariant.attributes.length > 0 && (
            <div className="space-y-3">
              <h2 className="text-sm font-semibold">Selected options</h2>

              <div className="flex flex-wrap gap-2">
                {selectedVariant.attributes.map((attribute) => (
                  <span
                    key={`${attribute.slug}-${attribute.value_slug}`}
                    className="rounded-lg bg-muted px-3 py-2 text-sm"
                  >
                    {attribute.name}: {attribute.value}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Stock status */}
          {selectedVariant && (
            <div className="flex items-center gap-2 text-sm">
              {selectedVariant.is_orderable ? (
                <>
                  <Check className="size-4 text-green-600" />
                  <span className="font-medium text-green-700">
                    Available to order
                  </span>
                  {selectedVariant.available_quantity > 0 && (
                    <span className="text-muted-foreground">
                      ({selectedVariant.available_quantity} available)
                    </span>
                  )}
                </>
              ) : (
                <span className="font-medium text-destructive">
                  Currently unavailable
                </span>
              )}
            </div>
          )}

          {/* Product policies */}
          <div className="grid gap-4 rounded-xl border border-border p-4 sm:grid-cols-2">
            <div className="flex items-start gap-3">
              <ShieldCheck className="mt-0.5 size-5 text-muted-foreground" />
              <div>
                <p className="text-sm font-medium">Return policy</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {product.is_returnable
                    ? `${product.return_window_days} days return window`
                    : 'This product is not returnable'}
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <Truck className="mt-0.5 size-5 text-muted-foreground" />
              <div>
                <p className="text-sm font-medium">Cash on delivery</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {product.is_cod_available
                    ? 'Available for this product'
                    : 'Not available for this product'}
                </p>
              </div>
            </div>
          </div>

          <p className="text-xs leading-5 text-muted-foreground">
            Cart and checkout functionality will be connected in the cart
            module.
          </p>
        </div>
      </div>

      {/* Description */}
      {product.description && (
        <section className="mt-16 border-t border-border pt-10">
          <h2 className="text-xl font-semibold">Product description</h2>
          <p className="mt-4 whitespace-pre-line text-sm leading-7 text-muted-foreground">
            {product.description}
          </p>
        </section>
      )}

      {/* Specifications */}
      {specifications.length > 0 && (
        <section className="mt-12 border-t border-border pt-10">
          <h2 className="text-xl font-semibold">Specifications</h2>

          <div className="mt-5 divide-y divide-border rounded-xl border border-border">
            {specifications.map(([key, value]) => (
              <div
                key={key}
                className="grid grid-cols-2 gap-4 px-4 py-3 text-sm"
              >
                <span className="font-medium capitalize">
                  {key.replaceAll('_', ' ')}
                </span>
                <span className="break-words text-muted-foreground">
                  {typeof value === 'object'
                    ? JSON.stringify(value)
                    : String(value ?? '—')}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Customer reviews */}
      <section className="mt-12 border-t border-border pt-10">
        <h2 className="text-xl font-semibold">Customer reviews</h2>

        {product.reviews.length > 0 ? (
          <div className="mt-6 grid gap-5 md:grid-cols-2">
            {product.reviews.map((review, index) => (
              <article
                key={`${review.created_at}-${index}`}
                className="rounded-xl border border-border p-5"
              >
                <div className="flex items-center justify-between gap-3">
                  <p className="font-semibold">
                    {'★'.repeat(Math.min(5, Math.max(0, review.rating)))}
                    <span className="ml-2 text-sm">
                      {review.rating}/5
                    </span>
                  </p>

                  {review.is_verified_purchase && (
                    <span className="text-xs text-green-700">
                      Verified purchase
                    </span>
                  )}
                </div>

                {review.title && (
                  <h3 className="mt-3 text-sm font-semibold">
                    {review.title}
                  </h3>
                )}

                <p className="mt-2 text-sm leading-6 text-muted-foreground">
                  {review.body}
                </p>

                <p className="mt-4 text-xs text-muted-foreground">
                  {new Date(review.created_at).toLocaleDateString('en-IN')}
                  {' · '}
                  {review.helpful_count} found helpful
                </p>

                {review.media.length > 0 && (
                  <div className="mt-3 flex gap-2">
                    {review.media.map((item, mediaIndex) => (
                      <div
                        key={`${item.url}-${mediaIndex}`}
                        className="relative size-20 overflow-hidden rounded-lg bg-muted"
                      >
                        <Image
                          src={item.url}
                          alt="Customer review"
                          fill
                          className="object-cover"
                        />
                      </div>
                    ))}
                  </div>
                )}
              </article>
            ))}
          </div>
        ) : (
          <p className="mt-4 text-sm text-muted-foreground">
            No customer reviews yet.
          </p>
        )}
      </section>
    </div>
  )
}

export default ProductDetailPage
