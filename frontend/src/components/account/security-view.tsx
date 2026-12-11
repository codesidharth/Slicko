import { useId, useRef, useState } from 'react'
import { LogOut, ShieldCheck } from 'lucide-react'
import { toast } from 'sonner'
import { FormAlert, SubmitButton } from '@/components/feedback/form-alert'
import { PasswordField } from '@/components/forms/form-field'
import { PasswordStrength } from '@/components/forms/password-strength'
import { Reveal } from '@/components/motion/reveal'
import { useAuth } from '@/context/auth-context'
import { accountApi } from '@/lib/api/account-api'
import { ApiError } from '@/lib/api/errors'
import { tokenStore } from '@/lib/api/token-store'
import { focusFirstInvalid } from '@/lib/focus'
import { Link } from '@/lib/router'
import { validateConfirm, validateNewPassword } from '@/lib/validation'

type Errors = { old?: string; next?: string; confirm?: string }

export function SecurityView() {
  const { user } = useAuth()
  const formRef = useRef<HTMLFormElement>(null)
  const strengthId = useId()
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  if (!user) return null

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    setSuccess(null)
    setFormError(null)

    const nextErrors: Errors = {
      old: oldPassword ? undefined : 'Enter your current password.',
      next:
        validateNewPassword(newPassword) ??
        (newPassword === oldPassword ? 'The new password must be different from the current one.' : undefined),
      confirm: validateConfirm(newPassword, confirm),
    }
    setErrors(nextErrors)
    if (Object.values(nextErrors).some(Boolean)) {
      focusFirstInvalid(formRef.current)
      return
    }

    const refresh = tokenStore.getRefresh()
    if (!refresh) {
      setFormError('Your session could not be verified. Please sign out and sign in again, then retry.')
      return
    }

    setPending(true)
    try {
      const result = await accountApi.changePassword({ old_password: oldPassword, new_password: newPassword, refresh })
      setOldPassword('')
      setNewPassword('')
      setConfirm('')
      setSuccess(result.detail)
      toast.success('Password changed.')
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.isUnauthorized) return
        setErrors({
          old: error.field('old_password'),
          next: error.fieldErrors.new_password?.join(' '),
          confirm: undefined,
        })
        const refreshProblem = error.field('refresh')
        const mapped = Boolean(error.field('old_password') || error.field('new_password'))
        setFormError(refreshProblem ?? error.detail ?? (mapped ? null : error.message))
        focusFirstInvalid(formRef.current)
      } else {
        setFormError('Something went wrong. Please try again.')
      }
    } finally {
      setPending(false)
    }
  }

  return (
    <div className="flex flex-col gap-8">
      <Reveal className="flex flex-col gap-2">
        <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">Security</p>
        <h1 className="text-3xl font-semibold tracking-tight text-foreground md:text-4xl">Password & sign-in</h1>
      </Reveal>

      {!user.has_password ? (
        <Reveal delay={0.05} className="flex items-start gap-4 rounded-3xl bg-accent p-6 text-accent-foreground">
          <ShieldCheck className="mt-0.5 size-5 shrink-0" aria-hidden="true" />
          <div className="flex flex-col gap-1">
            <h2 className="text-sm font-medium">You sign in with a phone code</h2>
            <p className="text-sm leading-relaxed">
              This account has no password, so there is nothing to change. Each sign-in is confirmed with a one-time code sent to
              your mobile number.
            </p>
          </div>
        </Reveal>
      ) : (
        <Reveal delay={0.05} className="flex flex-col gap-6 rounded-3xl border border-border bg-card p-6 md:p-8">
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-medium text-foreground">Change password</h2>
            <p className="text-sm leading-relaxed text-muted-foreground">
              You stay signed in on this device. Every other device and browser is signed out, so anyone else using your account has to
              sign in again with the new password.
            </p>
          </div>

          <FormAlert message={formError} />
          <FormAlert tone="success" message={success} />

          <form ref={formRef} noValidate onSubmit={onSubmit} className="flex max-w-md flex-col gap-5">
            <PasswordField
              label="Current password"
              name="current-password"
              autoComplete="current-password"
              value={oldPassword}
              onChange={(event) => {
                setOldPassword(event.target.value)
                if (errors.old) setErrors((current) => ({ ...current, old: undefined }))
              }}
              error={errors.old}
              disabled={pending}
              required
            />
            <PasswordField
              label="New password"
              name="new-password"
              autoComplete="new-password"
              maxLength={128}
              aria-describedby={strengthId}
              value={newPassword}
              onChange={(event) => {
                setNewPassword(event.target.value)
                if (errors.next) setErrors((current) => ({ ...current, next: undefined }))
              }}
              error={errors.next}
              disabled={pending}
              required
            />
            <PasswordStrength password={newPassword} id={strengthId} />
            <PasswordField
              label="Confirm new password"
              name="confirm-password"
              autoComplete="new-password"
              maxLength={128}
              value={confirm}
              onChange={(event) => {
                setConfirm(event.target.value)
                if (errors.confirm) setErrors((current) => ({ ...current, confirm: undefined }))
              }}
              error={errors.confirm}
              disabled={pending}
              required
            />
            <SubmitButton pending={pending} pendingLabel="Changing password…">
              Change password
            </SubmitButton>
          </form>
        </Reveal>
      )}

      <Reveal delay={0.1} className="flex items-start gap-4 rounded-3xl border border-border bg-card p-6">
        <LogOut className="mt-0.5 size-5 shrink-0 text-muted-foreground" aria-hidden="true" />
        <div className="flex flex-col gap-1">
          <h2 className="text-sm font-medium text-foreground">Forgot your password instead?</h2>
          <p className="text-sm leading-relaxed text-muted-foreground">
            If you can&apos;t remember it, sign out and use{' '}
            <Link href="/forgot-password" className="text-foreground underline underline-offset-4">
              Forgot password
            </Link>{' '}
            to get a reset link by email.
          </p>
        </div>
      </Reveal>
    </div>
  )
}
