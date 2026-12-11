
import { Link } from '@/lib/router'
import { ArrowUpRight, Heart, MapPin, Package, ShieldCheck, UserRound } from 'lucide-react'
import { Reveal } from '@/components/motion/reveal'
import { useAuth } from '@/context/auth-context'
import { displayName } from '@/lib/navigation'
import { UserAvatar } from './user-avatar'

const tiles = [
  { href: '/account/profile', title: 'Profile', body: 'Your name, photo and personal details.', icon: UserRound, live: true },
  { href: '/account/addresses', title: 'Addresses', body: 'Shipping and billing addresses with delivery notes.', icon: MapPin, live: true },
  { href: '/account/security', title: 'Security', body: 'Change your password and sign-in settings.', icon: ShieldCheck, live: true },
  { href: '/account/orders', title: 'Orders', body: 'Track, cancel and return purchases.', icon: Package, live: false },
  { href: '/account/wishlist', title: 'Wishlist', body: 'Products you saved for later.', icon: Heart, live: false },
]

export function AccountOverview() {
  const { user } = useAuth()
  if (!user) return null

  const memberSince = new Intl.DateTimeFormat('en-IN', { month: 'long', year: 'numeric' }).format(new Date(user.created_at))

  return (
    <div className="flex flex-col gap-10">
      <Reveal className="flex flex-col gap-6 sm:flex-row sm:items-center">
        <UserAvatar user={user} className="size-16 rounded-2xl" />
        <div className="flex flex-col gap-1">
          <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">{`Member since ${memberSince}`}</p>
          <h1 className="text-3xl font-semibold tracking-tight text-balance text-foreground md:text-4xl">
            {`Hello, ${displayName(user)}.`}
          </h1>
        </div>
      </Reveal>

      <ul className="grid gap-4 sm:grid-cols-2">
        {tiles.map((tile, index) => (
          <li key={tile.href}>
            <Reveal delay={index * 0.06}>
              <Link
                href={tile.href}
                className="group flex h-full flex-col gap-8 rounded-3xl border border-border bg-card p-6 transition-[border-color,transform] duration-300 hover:-translate-y-0.5 hover:border-foreground/20"
              >
                <div className="flex items-center justify-between">
                  <span className="flex size-11 items-center justify-center rounded-xl bg-muted text-foreground transition-colors duration-300 group-hover:bg-primary group-hover:text-primary-foreground">
                    <tile.icon className="size-5" aria-hidden="true" />
                  </span>
                  {tile.live ? (
                    <ArrowUpRight className="size-5 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden="true" />
                  ) : (
                    <span className="rounded-full bg-muted px-2.5 py-1 font-mono text-[10px] tracking-wider text-muted-foreground uppercase">Coming soon</span>
                  )}
                </div>
                <div className="flex flex-col gap-1">
                  <h2 className="text-lg font-medium tracking-tight text-foreground">{tile.title}</h2>
                  <p className="text-sm leading-relaxed text-muted-foreground">{tile.body}</p>
                </div>
              </Link>
            </Reveal>
          </li>
        ))}
      </ul>

      <Reveal className="flex items-start gap-4 rounded-3xl bg-accent p-6 text-accent-foreground">
        <ShieldCheck className="mt-0.5 size-5 shrink-0" aria-hidden="true" />
        <div className="flex flex-col gap-1">
          <h2 className="text-sm font-medium">Session security</h2>
          <p className="text-sm leading-relaxed">
            Your sign-in renews automatically while you shop. Signing out ends this session on SLICKO&apos;s servers, so the
            saved credentials can&apos;t be reused.
          </p>
        </div>
      </Reveal>
    </div>
  )
}
