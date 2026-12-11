import { useId, useRef, useState } from 'react'
import { LinkIcon } from 'lucide-react'
import { FormAlert, SubmitButton } from '@/components/feedback/form-alert'
import { PasswordField } from '@/components/forms/form-field'
import { PasswordStrength } from '@/components/forms/password-strength'
import { useAuth } from '@/context/auth-context'
import { authApi } from '@/lib/api/auth-api'
import { ApiError } from '@/lib/api/errors'
import { focusFirstInvalid } from '@/lib/focus'
import { Link, useRouter, useSearchParams } from '@/lib/router'
import { validateConfirm, validateNewPassword } from '@/lib/validation'

function InvalidLink() {
  return (
    <div role="alert" className="flex flex-col items-start gap-5 rounded-2xl border border-destructive/25 bg-destructive/[0.05] p-6">
      <span className="flex size-11 items-center justify-center rounded-xl bg-card text-destructive">
        <LinkIcon className="size-5" aria-hidden="true" />
      </span>
      <div className="flex flex-col gap-1">
        <h2 className="text-base font-medium text-foreground">This link isn&apos;t valid anymore</h2>
        <p className="text-sm leading-relaxed text-muted-foreground">
          Reset links work once and expire after 1 hour. Request a new one and use the latest email.
        </p>
      </div>
      <Link href="/forgot-password" className="inline-flex h-11 items-center rounded-full bg-primary px-5 text-sm font-medium text-primary-foreground">
        Request a new link
      </Link>
    </div>
  )
}

export function ResetPasswordForm() {
  const router = useRouter()
  const token = useSearchParams().get('token')
  const { status, logout } = useAuth()
  const formRef = useRef<HTMLFormElement>(null)
  const strengthId = useId()

  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<{ password?: string; confirm?: string }>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [invalid, setInvalid] = useState(false)

  if (!token || invalid) return <InvalidLink />

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending || !token) return
    const nextErrors = { password: validateNewPassword(password), confirm: validateConfirm(password, confirm) }
    setErrors(nextErrors)
    setFormError(null)
    if (nextErrors.password || nextErrors.confirm) {
      focusFirstInvalid(formRef.current)
      return
    }

    setPending(true)
    try {
      await authApi.resetPassword(token, password)
      // The server signed this user out everywhere; clear anything this browser still holds.
      if (status === 'authenticated') await logout()
      router.replace('/login?notice=password-reset')
    } catch (error) {
      if (error instanceof ApiError && error.status === 400 && error.fieldErrors.new_password) {
        setErrors({ password: error.fieldErrors.new_password.join(' ') })
        focusFirstInvalid(formRef.current)
      } else if (error instanceof ApiError && error.status === 400) {
        setInvalid(true) // unknown, used or expired link: the server gives one generic answer
      } else {
        setFormError(error instanceof ApiError ? error.message : 'Something went wrong. Please try again.')
      }
      setPending(false)
    }
  }

  return (
    <form ref={formRef} noValidate onSubmit={onSubmit} className="flex flex-col gap-5">
      <FormAlert message={formError} />
      <PasswordField
        label="New password"
        name="new-password"
        autoComplete="new-password"
        maxLength={128}
        aria-describedby={strengthId}
        value={password}
        onChange={(event) => {
          setPassword(event.target.value)
          if (errors.password) setErrors((current) => ({ ...current, password: undefined }))
        }}
        error={errors.password}
        disabled={pending}
        required
        autoFocus
      />
      <PasswordStrength password={password} id={strengthId} />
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
      <SubmitButton pending={pending} pendingLabel="Updating password…">
        Update password
      </SubmitButton>
    </form>
  )
}
