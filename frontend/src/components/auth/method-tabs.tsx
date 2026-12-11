import { Mail, Smartphone } from 'lucide-react'
import { useRef } from 'react'
import { type AuthMethod, panelId, tabId } from '@/lib/auth-tabs'
import { cn } from '@/lib/utils'

const methods: { value: AuthMethod; label: string; icon: typeof Mail }[] = [
  { value: 'email', label: 'Email', icon: Mail },
  { value: 'phone', label: 'Phone · OTP', icon: Smartphone },
]

/**
 * Email / Phone switch for the login and register screens. WAI-ARIA tabs: arrow keys, Home and End
 * move between them. Render the active form in an element with `id={panelId(prefix)}` and `role="tabpanel"`.
 */
export function MethodTabs({
  value,
  onChange,
  prefix,
  label = 'Sign-in method',
}: {
  value: AuthMethod
  onChange: (method: AuthMethod) => void
  prefix: string
  label?: string
}) {
  const refs = useRef<Record<AuthMethod, HTMLButtonElement | null>>({ email: null, phone: null })

  function onKeyDown(event: React.KeyboardEvent) {
    const index = methods.findIndex((method) => method.value === value)
    const last = methods.length - 1
    const target: Record<string, number> = {
      ArrowRight: (index + 1) % methods.length,
      ArrowDown: (index + 1) % methods.length,
      ArrowLeft: (index - 1 + methods.length) % methods.length,
      ArrowUp: (index - 1 + methods.length) % methods.length,
      Home: 0,
      End: last,
    }
    const nextIndex = target[event.key]
    if (nextIndex === undefined) return
    event.preventDefault()
    const next = methods[nextIndex].value
    onChange(next)
    refs.current[next]?.focus()
  }

  return (
    <div role="tablist" aria-label={label} onKeyDown={onKeyDown} className="grid grid-cols-2 gap-1 rounded-full bg-muted p-1">
      {methods.map((method) => {
        const selected = method.value === value
        return (
          <button
            key={method.value}
            ref={(element) => {
              refs.current[method.value] = element
            }}
            id={tabId(prefix, method.value)}
            type="button"
            role="tab"
            aria-selected={selected}
            aria-controls={panelId(prefix)}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(method.value)}
            className={cn(
              'flex h-10 items-center justify-center gap-2 rounded-full text-sm transition-colors outline-none focus-visible:ring-2 focus-visible:ring-primary',
              selected ? 'bg-card font-medium text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground',
            )}
          >
            <method.icon className="size-4" aria-hidden="true" />
            {method.label}
          </button>
        )
      })}
    </div>
  )
}
