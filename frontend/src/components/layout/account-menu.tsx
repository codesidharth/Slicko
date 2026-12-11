
import { Link } from '@/lib/router'
import { usePathname, useRouter } from '@/lib/router'
import { LogOut, MapPin, ShieldCheck, User as UserIcon, UserRound } from 'lucide-react'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useAuth } from '@/context/auth-context'
import { UserAvatar } from '@/components/account/user-avatar'
import { displayName, loginHref } from '@/lib/navigation'

export function AccountMenu() {
  const { status, user, logout } = useAuth()
  const router = useRouter()
  const pathname = usePathname()

  if (status === 'loading') {
    return <span aria-hidden="true" className="mx-1 size-8 animate-pulse rounded-full bg-muted" />
  }

  if (status === 'anonymous' || !user) {
    return (
      <Link
        href={loginHref(pathname !== '/' ? pathname : undefined)}
        className="flex h-10 items-center gap-2 rounded-full px-3 text-sm font-medium text-foreground hover:bg-muted"
      >
        <UserRound className="size-5" aria-hidden="true" />
        <span className="hidden sm:inline">Sign in</span>
      </Link>
    )
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <button
            type="button"
            aria-label={`Account menu for ${displayName(user)}`}
            className="flex size-10 items-center justify-center rounded-full hover:bg-muted"
          />
        }
      >
        <UserAvatar user={user} className="size-8 rounded-full" textClassName="text-xs" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuGroup>
          <DropdownMenuLabel className="flex flex-col gap-0.5">
            <span className="truncate text-sm font-medium text-foreground">{displayName(user)}</span>
            <span className="truncate text-xs font-normal text-muted-foreground">{user.email ?? user.phone}</span>
          </DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={() => router.push('/account')}>
          <UserIcon aria-hidden="true" />
          Account
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => router.push('/account/addresses')}>
          <MapPin aria-hidden="true" />
          Addresses
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => router.push('/account/security')}>
          <ShieldCheck aria-hidden="true" />
          Security
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          onClick={async () => {
            await logout()
            router.push('/')
          }}
        >
          <LogOut aria-hidden="true" />
          Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
