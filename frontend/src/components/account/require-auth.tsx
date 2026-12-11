
import { usePathname, useRouter } from '@/lib/router'
import { useEffect } from 'react'
import { PageLoader } from '@/components/feedback/form-alert'
import { useAuth } from '@/context/auth-context'
import { loginHref } from '@/lib/navigation'

/** UX-only guard. Every protected API still enforces auth on the server. */
export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { status } = useAuth()
  const router = useRouter()
  const pathname = usePathname()

  useEffect(() => {
    if (status === 'anonymous') router.replace(loginHref(pathname))
  }, [status, pathname, router])

  if (status !== 'authenticated') {
    return <PageLoader label={status === 'loading' ? 'Checking your session…' : 'Redirecting to sign in…'} />
  }
  return <>{children}</>
}
