import { RefreshCw, ShieldAlert, WifiOff, TriangleAlert } from 'lucide-react'
import { Link } from '@/lib/router'
import { ApiError } from '@/lib/api/errors'

/**
 * Full-section state for a load that failed.
 * 403 -> "you don't have access" (retrying will not help), network -> retry, anything else -> message + retry.
 * 401 never shows up here: the API client signs the user out and RequireAuth sends them to the login page.
 */
export function ApiErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const api = error instanceof ApiError ? error : null

  if (api?.isForbidden) {
    return (
      <div role="alert" className="flex flex-col items-start gap-4 rounded-3xl border border-border bg-card p-8">
        <span className="flex size-12 items-center justify-center rounded-2xl bg-muted">
          <ShieldAlert className="size-5 text-foreground" aria-hidden="true" />
        </span>
        <div className="flex flex-col gap-1">
          <h2 className="text-lg font-medium text-foreground">{"You don't have access to this"}</h2>
          <p className="max-w-md text-sm leading-relaxed text-muted-foreground">
            Your account type can&apos;t open this page. If you think that&apos;s a mistake, sign in with a different account or contact SLICKO support.
          </p>
        </div>
        <Link href="/account" className="inline-flex h-10 items-center rounded-full bg-ink px-5 text-sm font-medium text-ink-foreground">
          Back to your account
        </Link>
      </div>
    )
  }

  const Icon = api?.isNetwork ? WifiOff : TriangleAlert
  return (
    <div role="alert" className="flex flex-col items-start gap-4 rounded-3xl border border-dashed border-input bg-card p-8">
      <span className="flex size-12 items-center justify-center rounded-2xl bg-muted">
        <Icon className="size-5 text-foreground" aria-hidden="true" />
      </span>
      <div className="flex flex-col gap-1">
        <h2 className="text-lg font-medium text-foreground">{api?.isNetwork ? "Can't reach SLICKO" : "This didn't load"}</h2>
        <p className="max-w-md text-sm leading-relaxed text-muted-foreground">
          {api?.message ?? 'Something went wrong. Please try again.'}
        </p>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex h-10 items-center gap-2 rounded-full border border-border bg-background px-5 text-sm font-medium text-foreground transition-colors hover:bg-muted"
        >
          <RefreshCw className="size-4" aria-hidden="true" />
          Try again
        </button>
      )}
    </div>
  )
}
