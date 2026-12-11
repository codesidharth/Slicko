
import { Link } from '@/lib/router'
import { usePathname, useRouter } from '@/lib/router'
import { motion } from 'motion/react'
import { Heart, LayoutGrid, LogOut, MapPin, Package, ShieldCheck, UserRound } from 'lucide-react'
import { useAuth } from '@/context/auth-context'
import { cn } from '@/lib/utils'

export const accountLinks = [
  { href: '/account', label: 'Overview', icon: LayoutGrid },
  { href: '/account/profile', label: 'Profile', icon: UserRound },
  { href: '/account/addresses', label: 'Addresses', icon: MapPin },
  { href: '/account/security', label: 'Security', icon: ShieldCheck },
  { href: '/account/orders', label: 'Orders', icon: Package },
  { href: '/account/wishlist', label: 'Wishlist', icon: Heart },
]

export function AccountNav() {
  const pathname = usePathname()
  const router = useRouter()
  const { logout } = useAuth()

  return (
    <nav aria-label="Account" className="-mx-4 overflow-x-auto px-4 lg:mx-0 lg:overflow-visible lg:px-0">
      <ul className="flex gap-1 lg:flex-col">
        {accountLinks.map((link) => {
          const active = pathname === link.href
          return (
            <li key={link.href} className="relative">
              {active && (
                <motion.span
                  layoutId="account-nav-active"
                  className="absolute inset-0 rounded-full bg-ink lg:rounded-xl"
                  transition={{ type: 'spring', stiffness: 420, damping: 36 }}
                />
              )}
              <Link
                href={link.href}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'relative flex h-10 items-center gap-2.5 rounded-full px-4 text-sm whitespace-nowrap transition-colors lg:h-11 lg:rounded-xl',
                  active ? 'text-ink-foreground' : 'text-muted-foreground hover:bg-muted hover:text-foreground',
                )}
              >
                <link.icon className="size-4" aria-hidden="true" />
                {link.label}
              </Link>
            </li>
          )
        })}
        <li className="lg:mt-4 lg:border-t lg:border-border lg:pt-4">
          <button
            type="button"
            onClick={async () => {
              await logout()
              router.push('/')
            }}
            className="flex h-10 items-center gap-2.5 rounded-full px-4 text-sm whitespace-nowrap text-muted-foreground transition-colors hover:bg-muted hover:text-foreground lg:h-11 lg:w-full lg:rounded-xl"
          >
            <LogOut className="size-4" aria-hidden="true" />
            Sign out
          </button>
        </li>
      </ul>
    </nav>
  )
}
