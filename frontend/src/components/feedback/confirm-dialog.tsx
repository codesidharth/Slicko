import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { FormAlert } from '@/components/feedback/form-alert'
import { cn } from '@/lib/utils'

/**
 * Accessible confirm dialog (focus is trapped, Esc and the backdrop cancel). While `pending`
 * it cannot be dismissed and both buttons are disabled, so an action never runs twice.
 */
export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  pendingLabel = 'Please wait…',
  cancelLabel = 'Cancel',
  destructive = false,
  pending = false,
  error,
  onConfirm,
  onCancel,
  children,
}: {
  open: boolean
  title: string
  description: string
  confirmLabel: string
  pendingLabel?: string
  cancelLabel?: string
  destructive?: boolean
  pending?: boolean
  error?: string | null
  onConfirm: () => void
  onCancel: () => void
  /** Extra content between the text and the buttons, e.g. a password field. */
  children?: React.ReactNode
}) {
  return (
    <Dialog open={open} onOpenChange={(next) => !next && !pending && onCancel()}>
      <DialogContent>
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault()
            if (!pending) onConfirm()
          }}
          className="flex flex-col gap-5"
        >
          <DialogHeader>
            <DialogTitle>{title}</DialogTitle>
            <DialogDescription>{description}</DialogDescription>
          </DialogHeader>
          {children}
          <FormAlert message={error} />
          <DialogFooter>
            <button
              type="button"
              onClick={onCancel}
              disabled={pending}
              className="h-11 rounded-full border border-border bg-card px-5 text-sm font-medium text-foreground transition-colors hover:bg-muted disabled:cursor-not-allowed disabled:opacity-60"
            >
              {cancelLabel}
            </button>
            <button
              type="submit"
              disabled={pending}
              aria-busy={pending || undefined}
              className={cn(
                'inline-flex h-11 items-center justify-center gap-2 rounded-full px-5 text-sm font-medium transition-opacity disabled:cursor-not-allowed disabled:opacity-70',
                destructive ? 'bg-destructive text-primary-foreground' : 'bg-primary text-primary-foreground',
              )}
            >
              {pending && (
                <span aria-hidden="true" className="size-4 animate-spin rounded-full border-2 border-primary-foreground/30 border-t-primary-foreground" />
              )}
              {pending ? pendingLabel : confirmLabel}
            </button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
