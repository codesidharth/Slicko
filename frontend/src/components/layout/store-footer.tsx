import { Link } from '@/lib/router'
import { Logo } from './logo'

const columns = [
  {
    title: 'Shop',
    links: [
      { href: '/products', label: 'All products' },
      { href: '/category/fashion', label: 'Fashion' },
      { href: '/category/footwear', label: 'Footwear' },
      { href: '/category/home', label: 'Home' },
    ],
  },
  {
    title: 'Account',
    links: [
      { href: '/account', label: 'Your account' },
      { href: '/account/addresses', label: 'Addresses' },
      { href: '/login', label: 'Sign in' },
      { href: '/register', label: 'Create account' },
    ],
  },
  {
    title: 'Support',
    links: [
      { href: '/help', label: 'Help centre' },
      { href: '/privacy', label: 'Privacy' },
      { href: '/terms', label: 'Terms' },
    ],
  },
]

export function StoreFooter() {
  return (
    <footer className="mt-24 bg-ink text-ink-foreground">
      <div className="mx-auto grid max-w-7xl gap-12 px-4 py-16 md:grid-cols-[1.4fr_repeat(3,1fr)] md:px-8">
        <div className="flex flex-col gap-4">
          <Logo tone="light" />
          <p className="max-w-xs text-sm leading-relaxed text-ink-foreground/60">
            One account for fashion, footwear, home and tech — with saved addresses and a checkout that stays out of your way.
          </p>
        </div>
        {columns.map((column) => (
          <nav key={column.title} aria-label={column.title}>
            <h2 className="mb-4 font-mono text-xs tracking-widest text-ink-foreground/50 uppercase">{column.title}</h2>
            <ul className="flex flex-col gap-2.5">
              {column.links.map((link) => (
                <li key={link.href}>
                  <Link href={link.href} className="text-sm text-ink-foreground/80 transition-colors hover:text-ink-foreground">
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div aria-hidden="true" className="overflow-hidden px-4 md:px-8">
        <p className="mx-auto max-w-7xl translate-y-[18%] text-[22vw] leading-none font-semibold tracking-tighter text-ink-foreground/[0.06] select-none lg:text-[17rem]">
          SLICKO
        </p>
      </div>
      <div className="border-t border-ink-foreground/10">
        <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 py-6 text-xs text-ink-foreground/50 md:flex-row md:justify-between md:px-8">
          <p>{`© ${new Date().getFullYear()} SLICKO. All rights reserved.`}</p>
          <p>Built for web and mobile on one shared API.</p>
        </div>
      </div>
    </footer>
  )
}
