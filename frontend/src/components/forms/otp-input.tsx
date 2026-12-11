import { useEffect, useRef } from 'react'
import { cn } from '@/lib/utils'

/**
 * Six one-digit boxes behaving like one field: numeric keypad, auto-advance, Backspace goes back,
 * arrow keys move, paste (or SMS autofill) of the whole code fills every box.
 * `value` is always a contiguous string of digits, so boxes fill left to right.
 */
export function OtpInput({
  value,
  onChange,
  onComplete,
  length = 6,
  disabled,
  invalid,
  autoFocus,
  describedBy,
  label = 'Verification code',
}: {
  value: string
  onChange: (value: string) => void
  onComplete?: (value: string) => void
  length?: number
  disabled?: boolean
  invalid?: boolean
  autoFocus?: boolean
  describedBy?: string
  label?: string
}) {
  const refs = useRef<(HTMLInputElement | null)[]>([])
  // Handlers run before React re-renders, so they must read the newest value from a ref, not from the
  // closure. Otherwise moving focus to the next box makes that box's onFocus see the OLD value and bounce back.
  const latest = useRef(value)
  useEffect(() => {
    latest.current = value
  }, [value])

  function focusAt(index: number) {
    refs.current[Math.max(0, Math.min(length - 1, index))]?.focus()
  }

  function commit(next: string) {
    const clean = next.replace(/\D/g, '').slice(0, length)
    latest.current = clean
    onChange(clean)
    if (clean.length === length) onComplete?.(clean)
    return clean
  }

  return (
    <div role="group" aria-label={`${length}-digit ${label.toLowerCase()}`} aria-describedby={describedBy} className="flex justify-between gap-2 sm:gap-3">
      {Array.from({ length }, (_, index) => (
        <input
          key={index}
          ref={(element) => {
            refs.current[index] = element
          }}
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          autoComplete={index === 0 ? 'one-time-code' : 'off'}
          autoFocus={autoFocus && index === 0}
          disabled={disabled}
          aria-label={`${label}, digit ${index + 1} of ${length}`}
          aria-invalid={invalid ? true : undefined}
          value={value[index] ?? ''}
          onFocus={(event) => {
            // Boxes fill left to right: jump to the first empty one if a later box is clicked.
            const current = latest.current
            if (index > current.length) focusAt(current.length)
            else event.target.select()
          }}
          onChange={(event) => {
            const current = latest.current
            const typed = event.target.value.replace(/\D/g, '')
            if (!typed) {
              commit(current.slice(0, index) + current.slice(index + 1))
              return
            }
            const next = commit(current.slice(0, index) + typed + current.slice(index + typed.length))
            focusAt(Math.min(index + typed.length, next.length, length - 1))
          }}
          onKeyDown={(event) => {
            const current = latest.current
            if (event.key === 'Backspace' && !current[index] && index > 0) {
              event.preventDefault()
              commit(current.slice(0, index - 1))
              focusAt(index - 1)
            } else if (event.key === 'ArrowLeft') {
              event.preventDefault()
              focusAt(index - 1)
            } else if (event.key === 'ArrowRight') {
              event.preventDefault()
              focusAt(Math.min(index + 1, current.length))
            }
          }}
          onPaste={(event) => {
            const text = event.clipboardData.getData('text').replace(/\D/g, '')
            if (!text) return
            event.preventDefault()
            const next = commit(text)
            focusAt(Math.min(next.length, length - 1))
          }}
          className={cn(
            'h-14 w-full min-w-0 rounded-xl border border-input bg-card text-center text-xl font-semibold text-foreground outline-none transition-[border-color,box-shadow] hover:border-foreground/25 focus-visible:border-primary focus-visible:ring-4 focus-visible:ring-primary/12 aria-invalid:border-destructive disabled:cursor-not-allowed disabled:opacity-60 sm:h-16 sm:text-2xl',
          )}
        />
      ))}
    </div>
  )
}
