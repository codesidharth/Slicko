import { useId } from 'react'
import { ChevronDown } from 'lucide-react'
import { FieldError, inputClassName } from '@/components/forms/form-field'
import { cn } from '@/lib/utils'

type SelectFieldProps = Omit<React.ComponentProps<'select'>, 'id'> & {
  label: string
  error?: string
  hint?: string
  optional?: boolean
}

/** Native <select> styled like FormField: best keyboard, screen-reader and mobile behaviour for long lists. */
export function SelectField({ label, error, hint, optional, className, children, ...props }: SelectFieldProps) {
  const id = useId()
  const errorId = `${id}-error`
  const hintId = `${id}-hint`
  const describedBy = [error ? errorId : null, hint ? hintId : null].filter(Boolean).join(' ') || undefined

  return (
    <div className={cn('flex flex-col gap-2', className)}>
      <label htmlFor={id} className="flex items-baseline justify-between text-sm font-medium text-foreground">
        {label}
        {optional && <span className="text-xs font-normal text-muted-foreground">Optional</span>}
      </label>
      <div className="relative">
        <select
          id={id}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cn(inputClassName, 'appearance-none pr-11')}
          {...props}
        >
          {children}
        </select>
        <ChevronDown className="pointer-events-none absolute top-1/2 right-4 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
      </div>
      {hint && !error && (
        <p id={hintId} className="text-xs leading-relaxed text-muted-foreground">
          {hint}
        </p>
      )}
      <FieldError id={errorId} message={error} />
    </div>
  )
}
