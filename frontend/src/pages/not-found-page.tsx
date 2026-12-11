import { Link } from '@/lib/router'
import { usePageTitle } from '@/lib/use-page-title'
import { Logo } from '@/components/layout/logo'

export default function NotFoundPage() {
  usePageTitle('Page not found')

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-8 px-6 text-center">
      <Logo />
      <div className="flex flex-col gap-3">
        <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">Error 404</p>
        <h1 className="text-4xl font-semibold tracking-tight text-balance text-foreground md:text-6xl">This page isn&apos;t on the shelf.</h1>
        <p className="mx-auto max-w-md leading-relaxed text-muted-foreground">The link may be broken, or the page may have moved.</p>
      </div>
      <Link href="/" className="inline-flex h-12 items-center rounded-full bg-primary px-6 text-sm font-medium text-primary-foreground">
        Back to SLICKO
      </Link>
    </main>
  )
}
