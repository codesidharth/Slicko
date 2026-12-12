import { useCategories } from '@/lib/use-categories'

export function DepartmentMarquee() {
  const { categories } = useCategories()
  if (categories.length === 0) return null

  const items = [...categories, ...categories]
  return (
    <div aria-hidden="true" className="overflow-hidden border-y border-border bg-card py-5">
      <div className="flex w-max animate-marquee gap-10 motion-reduce:animate-none">
        {[...items, ...items].map((category, index) => (
          <span key={`${category.slug}-${index}`} className="flex items-center gap-10 text-2xl font-medium tracking-tight text-foreground md:text-3xl">
            {category.name}
            <span className="size-2 rounded-full bg-primary" />
          </span>
        ))}
      </div>
    </div>
  )
}
