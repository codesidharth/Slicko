import { Image } from '@/components/ui/image'
import { Link } from '@/lib/router'
import { ArrowRight, KeyRound, MapPinned, Smartphone } from 'lucide-react'
import { Reveal } from '@/components/motion/reveal'

const points = [
  {
    icon: KeyRound,
    title: 'Sessions you control',
    body: 'Short-lived access with automatic, rotating renewal. Signing out revokes the session on our side — not just in your browser.',
  },
  {
    icon: MapPinned,
    title: 'Addresses, saved once',
    body: 'Keep home, work and gift addresses with delivery notes, and pick separate defaults for shipping and billing.',
  },
  {
    icon: Smartphone,
    title: 'Same account everywhere',
    body: 'The SLICKO web store and mobile app run on one shared account, so your details follow you between devices.',
  },
]

export function AccountPromise() {
  return (
    <section aria-labelledby="account-title" className="mx-auto max-w-7xl px-4 md:px-8">
      <div className="grid overflow-hidden rounded-[32px] bg-ink text-ink-foreground lg:grid-cols-2">
        <div className="flex flex-col gap-10 p-8 md:p-14">
          <Reveal className="flex flex-col gap-4">
            <p className="font-mono text-xs tracking-widest text-ink-foreground/50 uppercase">Your SLICKO account</p>
            <h2 id="account-title" className="text-3xl font-semibold tracking-tight text-balance md:text-5xl">
              Built to be trusted before you buy anything.
            </h2>
          </Reveal>
          <ul className="flex flex-col">
            {points.map((point, index) => (
              <li key={point.title}>
                <Reveal delay={index * 0.08} className="flex gap-4 border-t border-ink-foreground/10 py-6">
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-ink-foreground/[0.07]">
                    <point.icon className="size-5 text-ink-foreground" aria-hidden="true" />
                  </span>
                  <div className="flex flex-col gap-1.5">
                    <h3 className="text-base font-medium">{point.title}</h3>
                    <p className="text-sm leading-relaxed text-ink-foreground/60">{point.body}</p>
                  </div>
                </Reveal>
              </li>
            ))}
          </ul>
          <Reveal>
            <Link
              href="/register"
              className="group inline-flex h-12 w-fit items-center gap-2 rounded-full bg-ink-foreground px-6 text-sm font-medium text-ink transition-transform hover:scale-[1.02]"
            >
              Create a free account
              <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
            </Link>
          </Reveal>
        </div>
        <div className="relative min-h-80 lg:min-h-full">
          <Image
            src="/images/auth.png"
            alt="Folded garments, white sneakers and a cobalt tote on a stone plinth"
            fill
            sizes="(min-width: 1024px) 50vw, 100vw"
            className="object-cover"
          />
        </div>
      </div>
    </section>
  )
}
