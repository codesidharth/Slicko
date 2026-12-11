
import { AnimatePresence, motion } from 'motion/react'
import { AlertTriangle, CheckCircle2, Info } from 'lucide-react'
import { cn } from '@/lib/utils'

const tones = {
  error: { icon: AlertTriangle, className: 'border-destructive/25 bg-destructive/[0.06] text-destructive' },
  info: { icon: Info, className: 'border-primary/20 bg-accent text-accent-foreground' },
  success: { icon: CheckCircle2, className: 'border-success/25 bg-success/[0.07] text-success' },
}

export function FormAlert({ message, tone = 'error' }: { message?: string | null; tone?: keyof typeof tones }) {
  const { icon: Icon, className } = tones[tone]
  return (
    <div aria-live="polite" role={tone === 'error' ? 'alert' : 'status'}>
      <AnimatePresence initial={false}>
        {message && (
          <motion.div
            initial={{ opacity: 0, y: -6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.2 }}
            className={cn('flex items-start gap-2.5 rounded-xl border px-4 py-3 text-sm leading-relaxed', className)}
          >
            <Icon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span>{message}</span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export function SubmitButton({
  pending,
  children,
  pendingLabel,
  className,
  ...props
}: React.ComponentProps<'button'> & { pending?: boolean; pendingLabel?: string }) {
  return (
    <button
      type="submit"
      disabled={pending || props.disabled}
      aria-busy={pending || undefined}
      className={cn(
        'relative inline-flex h-12 w-full items-center justify-center gap-2 overflow-hidden rounded-full bg-primary px-6 text-sm font-medium text-primary-foreground transition-[transform,opacity] hover:opacity-95 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-70',
        className,
      )}
      {...props}
    >
      {pending && (
        <span aria-hidden="true" className="size-4 animate-spin rounded-full border-2 border-primary-foreground/30 border-t-primary-foreground" />
      )}
      {pending ? (pendingLabel ?? 'Please wait…') : children}
    </button>
  )
}

export function PageLoader({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex min-h-[50vh] flex-col items-center justify-center gap-4">
      <span className="flex gap-1.5" aria-hidden="true">
        {[0, 1, 2].map((index) => (
          <span
            key={index}
            className="size-2 animate-bounce rounded-full bg-primary"
            style={{ animationDelay: `${index * 120}ms` }}
          />
        ))}
      </span>
      <span className="text-sm text-muted-foreground">{label}</span>
    </div>
  )
}
