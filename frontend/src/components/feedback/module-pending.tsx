import { Link } from '@/lib/router'
import { ArrowLeft } from 'lucide-react'
import { Reveal } from '@/components/motion/reveal'

export function ModulePending({
  eyebrow,
  title,
  description,
  module,
  action = { href: '/', label: 'Back to home' },
}: {
  eyebrow: string
  title: string
  description: string
  module?: string
  action?: { href: string; label: string }
}) {
  return (
    <section className="mx-auto flex max-w-7xl flex-col px-4 py-20 md:px-8 md:py-28">
      <Reveal className="flex max-w-2xl flex-col gap-6">
        <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">{eyebrow}</p>
        <h1 className="text-4xl font-semibold tracking-tight text-balance text-foreground md:text-6xl">{title}</h1>
        <p className="text-lg leading-relaxed text-pretty text-muted-foreground">{description}</p>
        {module && (
          <p className="inline-flex w-fit items-center gap-2 rounded-full bg-accent px-3 py-1.5 text-xs font-medium text-accent-foreground">
            <span className="size-1.5 rounded-full bg-primary" aria-hidden="true" />
            {module}
          </p>
        )}
        <Link href={action.href} className="group mt-2 inline-flex w-fit items-center gap-2 text-sm font-medium text-foreground">
          <ArrowLeft className="size-4 transition-transform group-hover:-translate-x-0.5" aria-hidden="true" />
          {action.label}
        </Link>
      </Reveal>
    </section>
  )
}
