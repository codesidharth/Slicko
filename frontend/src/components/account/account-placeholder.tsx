import { Link } from '@/lib/router'
import { Reveal } from '@/components/motion/reveal'

export function AccountPlaceholder({
  eyebrow,
  title,
  body,
  module,
}: {
  eyebrow: string
  title: string
  body: string
  module: string
}) {
  return (
    <div className="flex flex-col gap-8">
      <Reveal className="flex flex-col gap-2">
        <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">{eyebrow}</p>
        <h1 className="text-3xl font-semibold tracking-tight text-foreground md:text-4xl">{title}</h1>
      </Reveal>
      <Reveal delay={0.05} className="flex flex-col items-start gap-5 rounded-3xl border border-dashed border-input bg-card p-8 md:p-12">
        <p className="max-w-md leading-relaxed text-pretty text-muted-foreground">{body}</p>
        <span className="inline-flex items-center gap-2 rounded-full bg-accent px-3 py-1.5 text-xs font-medium text-accent-foreground">
          <span className="size-1.5 rounded-full bg-primary" aria-hidden="true" />
          {module}
        </span>
        <Link href="/products" className="inline-flex h-11 items-center rounded-full bg-ink px-5 text-sm font-medium text-ink-foreground">
          Explore the store
        </Link>
      </Reveal>
    </div>
  )
}
