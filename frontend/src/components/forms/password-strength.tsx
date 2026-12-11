import { Check, Circle } from 'lucide-react'
import { passwordChecks, passwordStrength } from '@/lib/validation'
import { cn } from '@/lib/utils'

/** Live hints under a "new password" field. Required rules mirror what the server enforces. */
export function PasswordStrength({ password, id }: { password: string; id?: string }) {
  const checks = passwordChecks(password)
  const { score, label } = passwordStrength(password)
  const barColor = score === 3 ? 'bg-success' : score === 2 ? 'bg-primary' : 'bg-destructive'

  return (
    <div id={id} className="flex flex-col gap-3 rounded-2xl bg-muted/60 p-4">
      <div className="flex items-center gap-3">
        <div className="flex flex-1 gap-1" aria-hidden="true">
          {[1, 2, 3].map((step) => (
            <span key={step} className={cn('h-1.5 flex-1 rounded-full bg-foreground/10 transition-colors', score >= step && barColor)} />
          ))}
        </div>
        <span className="min-w-14 text-right text-xs font-medium text-muted-foreground" aria-live="polite">
          {label ? `Strength: ${label}` : 'Strength'}
        </span>
      </div>
      <ul className="flex flex-col gap-1.5">
        {checks.map((check) => (
          <li key={check.id} className={cn('flex items-center gap-2 text-xs', check.met ? 'text-success' : 'text-muted-foreground')}>
            {check.met ? <Check className="size-3.5" aria-hidden="true" /> : <Circle className="size-3.5" aria-hidden="true" />}
            <span>{check.label}</span>
            <span className="sr-only">{check.met ? '(done)' : check.required ? '(required)' : '(optional)'}</span>
          </li>
        ))}
      </ul>
      <p className="text-xs leading-relaxed text-muted-foreground">Also avoid common passwords and anything close to your name or email.</p>
    </div>
  )
}
