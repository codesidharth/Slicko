import { useRef, useState } from 'react'
import { MailCheck } from 'lucide-react'
import { FormAlert, SubmitButton } from '@/components/feedback/form-alert'
import { FormField } from '@/components/forms/form-field'
import { authApi } from '@/lib/api/auth-api'
import { ApiError } from '@/lib/api/errors'
import { focusFirstInvalid } from '@/lib/focus'
import { validateEmail } from '@/lib/validation'

/**
 * Asks for the email and always shows the same neutral result, so nobody can use this
 * form to find out which emails have an account.
 */
export function ForgotPasswordForm() {
  const formRef = useRef<HTMLFormElement>(null)
  const [email, setEmail] = useState('')
  const [error, setError] = useState<string | undefined>()
  const [formError, setFormError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [sentTo, setSentTo] = useState<string | null>(null)

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const problem = validateEmail(email)
    setError(problem)
    setFormError(null)
    if (problem) {
      focusFirstInvalid(formRef.current)
      return
    }
    setPending(true)
    try {
      await authApi.forgotPassword(email.trim())
      setSentTo(email.trim())
    } catch (err) {
      if (err instanceof ApiError && err.status === 400 && err.field('email')) {
        setError(err.field('email'))
        focusFirstInvalid(formRef.current)
      } else {
        setFormError(err instanceof ApiError ? err.message : 'Something went wrong. Please try again.')
      }
    } finally {
      setPending(false)
    }
  }

  if (sentTo) {
    return (
      <div className="flex flex-col gap-5" role="status">
        <div className="flex items-start gap-4 rounded-2xl border border-success/25 bg-success/[0.07] p-5 text-success">
          <MailCheck className="mt-0.5 size-5 shrink-0" aria-hidden="true" />
          <div className="flex flex-col gap-1">
            <h2 className="text-sm font-medium">Check your inbox</h2>
            <p className="text-sm leading-relaxed">
              {`If an account exists for ${sentTo}, we've sent a link to reset the password.`}
            </p>
          </div>
        </div>
        <p className="text-sm leading-relaxed text-muted-foreground">
          The link works once and expires in 1 hour. It can take a minute to arrive; check your spam folder too.
        </p>
        <button
          type="button"
          onClick={() => {
            setSentTo(null)
            setEmail('')
          }}
          className="h-11 w-fit rounded-full border border-border bg-card px-5 text-sm font-medium text-foreground transition-colors hover:bg-muted"
        >
          Use a different email
        </button>
      </div>
    )
  }

  return (
    <form ref={formRef} noValidate onSubmit={onSubmit} className="flex flex-col gap-5">
      <FormAlert message={formError} />
      <FormField
        label="Email"
        type="email"
        name="email"
        autoComplete="email"
        inputMode="email"
        placeholder="you@example.com"
        value={email}
        onChange={(event) => {
          setEmail(event.target.value)
          if (error) setError(undefined)
        }}
        error={error}
        disabled={pending}
        required
        autoFocus
      />
      <SubmitButton pending={pending} pendingLabel="Sending link…">
        Send reset link
      </SubmitButton>
    </form>
  )
}
