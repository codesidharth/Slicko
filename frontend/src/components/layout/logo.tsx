import { Link } from '@/lib/router'
import { cn } from '@/lib/utils'

/**
 * SLICKO brand logo. `tone="ink"` is for light backgrounds (dark lettering);
 * `tone="light"` is for dark backgrounds such as the footer (white lettering).
 * Size it from the outside with a height class, e.g. <Logo className="h-10" />.
 */
export function Logo({ className, tone = 'ink' }: { className?: string; tone?: 'ink' | 'light' }) {
  const src = tone === 'light' ? '/brand/slicko-logo-light.png' : '/brand/slicko-logo.png'

  return (
    <Link
      href="/"
      aria-label="SLICKO home"
      className="inline-flex shrink-0 items-center rounded-md transition-opacity hover:opacity-85 focus-visible:outline-2 focus-visible:outline-offset-4"
    >
      <img
        src={src}
        alt=""
        width={900}
        height={262}
        decoding="async"
        className={cn('h-8 w-auto select-none md:h-9', className)}
      />
    </Link>
  )
}
