import { useState, type FormEvent } from 'react'
import { cn } from '@/lib/utils'
import type { CatalogBrand, Category } from '@/types/catalog'

const fieldClass =
  'h-10 w-full rounded-lg border border-input bg-background px-3 text-sm outline-none transition-colors focus:border-ring focus:ring-2 focus:ring-ring/20'

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3 border-b border-border pb-5 last:border-b-0 last:pb-0">
      <h3 className="font-mono text-xs tracking-widest text-muted-foreground uppercase">{title}</h3>
      {children}
    </section>
  )
}

function PriceFilter({
  min,
  max,
  onApply,
}: {
  min: string
  max: string
  onApply: (min: string, max: string) => void
}) {
  const [minValue, setMinValue] = useState(min)
  const [maxValue, setMaxValue] = useState(max)
  const [error, setError] = useState('')

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const lo = minValue.trim()
    const hi = maxValue.trim()

    if ((lo && !(Number(lo) >= 0)) || (hi && !(Number(hi) >= 0))) {
      setError('Enter valid, non-negative prices.')
      return
    }
    if (lo && hi && Number(lo) > Number(hi)) {
      setError('Minimum price cannot be higher than maximum price.')
      return
    }
    setError('')
    onApply(lo, hi)
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <label htmlFor="filter-min-price" className="text-xs font-medium">
            Min (₹)
          </label>
          <input
            id="filter-min-price"
            type="number"
            inputMode="decimal"
            min="0"
            step="1"
            value={minValue}
            onChange={(event) => setMinValue(event.target.value)}
            placeholder="0"
            aria-invalid={error ? true : undefined}
            className={fieldClass}
          />
        </div>
        <div className="space-y-1.5">
          <label htmlFor="filter-max-price" className="text-xs font-medium">
            Max (₹)
          </label>
          <input
            id="filter-max-price"
            type="number"
            inputMode="decimal"
            min="0"
            step="1"
            value={maxValue}
            onChange={(event) => setMaxValue(event.target.value)}
            placeholder="Any"
            aria-invalid={error ? true : undefined}
            className={fieldClass}
          />
        </div>
      </div>
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
      <button
        type="submit"
        className="h-9 w-full rounded-lg border border-input text-sm font-medium transition-colors hover:bg-muted"
      >
        Apply price
      </button>
    </form>
  )
}

export interface FilterPanelProps {
  showCategory: boolean
  categories: Category[] // flattened, with depth
  category: string
  onCategoryChange: (slug: string) => void
  brands: CatalogBrand[]
  brand: string
  onBrandChange: (slug: string) => void
  minPrice: string
  maxPrice: string
  onPriceChange: (min: string, max: string) => void
}

export function FilterPanel({
  showCategory,
  categories,
  category,
  onCategoryChange,
  brands,
  brand,
  onBrandChange,
  minPrice,
  maxPrice,
  onPriceChange,
}: FilterPanelProps) {
  return (
    <div className="space-y-5">
      {showCategory && (
        <Section title="Category">
          <label htmlFor="filter-category" className="sr-only">
            Category
          </label>
          <select
            id="filter-category"
            value={category}
            onChange={(event) => onCategoryChange(event.target.value)}
            className={fieldClass}
          >
            <option value="">All categories</option>
            {categories.map((item) => (
              <option key={item.id} value={item.slug}>
                {'— '.repeat(item.depth)}
                {item.name}
              </option>
            ))}
          </select>
        </Section>
      )}

      {(brands.length > 0 || brand) && (
        <Section title="Brand">
          <ul className="space-y-1" aria-label="Brands">
            <li>
              <button
                type="button"
                aria-pressed={brand === ''}
                onClick={() => onBrandChange('')}
                className={cn(
                  'flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-muted',
                  brand === '' && 'bg-muted font-medium',
                )}
              >
                All brands
              </button>
            </li>
            {brands.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  aria-pressed={brand === item.slug}
                  onClick={() => onBrandChange(item.slug)}
                  className={cn(
                    'flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-muted',
                    brand === item.slug && 'bg-muted font-medium',
                  )}
                >
                  <span className="truncate">{item.name}</span>
                  <span className="text-xs text-muted-foreground">{item.product_count}</span>
                </button>
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section title="Price">
        {/* key: re-seed the inputs whenever the URL-driven values change (e.g. "Clear all"). */}
        <PriceFilter key={`${minPrice}-${maxPrice}`} min={minPrice} max={maxPrice} onApply={onPriceChange} />
      </Section>
    </div>
  )
}
