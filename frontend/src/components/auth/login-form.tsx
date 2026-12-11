import { Link } from '@/lib/router'
import { useRouter, useSearchParams } from '@/lib/router'
import { useEffect, useState } from 'react'
import { FormAlert, SubmitButton } from '@/components/feedback/form-alert'
import { FormField, PasswordField } from '@/components/forms/form-field'
import { useAuth } from '@/context/auth-context'
import { ApiError } from '@/lib/api/errors'
import { safeNextPath } from '@/lib/navigation'
import { validateEmail } from '@/lib/validation'
import { type AuthMethod, panelId, tabId } from '@/lib/auth-tabs'
import { MethodTabs } from './method-tabs'
import { PhoneOtpFlow } from './phone-otp-flow'

const NOTICES: Record<string, string> = {
  'password-reset': 'Your password was updated. Sign in with the new password.',
}

export function LoginForm() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const next = safeNextPath(searchParams.get('next'))
  const notice = NOTICES[searchParams.get('notice') ?? '']
  const { login, status, sessionExpired } = useAuth()

  const [method, setMethod] = useState<AuthMethod>('email')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  useEffect(() => {
    if (status === 'authenticated' && !pending) router.replace(next)
  }, [status, pending, next, router])

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return

    const nextErrors = {
      email: validateEmail(email),
      password: password ? undefined : 'Enter your password.',
    }
    setErrors(nextErrors)
    setFormError(null)
    if (nextErrors.email || nextErrors.password) return

    setPending(true)
    try {
      await login(email, password, remember)
      router.replace(next)
    } catch (error) {
      setPassword('')
      if (error instanceof ApiError) {
        if (error.status === 401) setFormError('Invalid email or password.')
        else if (error.status === 400 && Object.keys(error.fieldErrors).length) {
          setErrors({ email: error.field('email'), password: error.field('password') })
          if (error.detail) setFormError(error.detail)
        } else setFormError(error.message)
      } else {
        setFormError('Something went wrong. Please try again.')
      }
      setPending(false)
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <MethodTabs value={method} onChange={setMethod} prefix="login" />

      {notice && !formError && <FormAlert tone="success" message={notice} />}
      {sessionExpired && !formError && !notice && (
        <FormAlert tone="info" message="Your session ended. Sign in again to continue where you left off." />
      )}

      <div role="tabpanel" id={panelId('login')} aria-labelledby={tabId('login', method)} className="flex flex-col gap-6">
        {method === 'phone' ? (
          <PhoneOtpFlow purpose="login" />
        ) : (
          <>
            <FormAlert message={formError} />

            <form noValidate onSubmit={onSubmit} className="flex flex-col gap-5">
              <FormField
                label="Email"
                type="email"
                name="email"
                autoComplete="email"
                inputMode="email"
                placeholder="you@example.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                error={errors.email}
                required
              />
              <div className="flex flex-col gap-2">
                <PasswordField
                  label="Password"
                  name="password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  error={errors.password}
                  required
                />
                <Link href="/forgot-password" className="self-end text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline">
                  Forgot password?
                </Link>
              </div>

              <label className="flex cursor-pointer items-start gap-3 text-sm text-foreground">
                <input
                  type="checkbox"
                  checked={remember}
                  onChange={(event) => setRemember(event.target.checked)}
                  className="mt-0.5 size-4 rounded accent-primary"
                />
                <span className="flex flex-col gap-0.5">
                  Keep me signed in on this device
                  <span className="text-xs text-muted-foreground">Stays signed in after you close the browser. Avoid on shared computers.</span>
                </span>
              </label>

              <SubmitButton pending={pending} pendingLabel="Signing in…">
                Sign in
              </SubmitButton>
            </form>
          </>
        )}
      </div>
    </div>
  )
}
