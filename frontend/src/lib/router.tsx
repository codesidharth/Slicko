import { forwardRef, useMemo } from 'react'
import {
  Link as RouterLink,
  useLocation,
  useNavigate,
  useSearchParams as useRouterSearchParams,
  type LinkProps as RouterLinkProps,
} from 'react-router-dom'

/**
 * Thin wrappers so components keep a simple `href`-style API
 * (`<Link href="/cart">`, `router.push('/')`) on top of React Router.
 */
type LinkProps = Omit<RouterLinkProps, 'to'> & { href: string }

export const Link = forwardRef<HTMLAnchorElement, LinkProps>(function Link({ href, ...props }, ref) {
  return <RouterLink ref={ref} to={href} {...props} />
})

export function useRouter() {
  const navigate = useNavigate()
  return useMemo(
    () => ({
      push: (to: string) => navigate(to),
      replace: (to: string) => navigate(to, { replace: true }),
      back: () => navigate(-1),
    }),
    [navigate],
  )
}

/** Current path without the query string, e.g. `/account/addresses`. */
export function usePathname() {
  return useLocation().pathname
}

/** Read-only query params, e.g. `useSearchParams().get('next')`. */
export function useSearchParams() {
  return useRouterSearchParams()[0]
}
