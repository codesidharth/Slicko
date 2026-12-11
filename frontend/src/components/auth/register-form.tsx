
import { Link } from '@/lib/router'
import { useRouter, useSearchParams } from '@/lib/router'
import { useEffect, useState } from 'react'
import { FormAlert, SubmitButton } from '@/components/feedback/form-alert'
import { FormField, PasswordField } from '@/components/forms/form-field'
import { useAuth } from '@/context/auth-context'
import { ApiError } from '@/lib/api/errors'
import { safeNextPath } from '@/lib/navigation'
import { validateEmail, validateName, validatePhone } from '@/lib/validation'
import { type AuthMethod, panelId, tabId } from '@/lib/auth-tabs'
import { MethodTabs } from './method-tabs'
import { PhoneOtpFlow } from './phone-otp-flow'

type Field = 'first_name' | 'last_name' | 'email' | 'phone' | 'password' | 'confirm'
type Errors = Partial<Record<Field, string>>

function EmailRegisterForm() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const next = safeNextPath(searchParams.get('next'))
  const { register, status } = useAuth()

  const [values, setValues] = useState({ first_name: '', last_name: '', email: '', phone: '' })
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  useEffect(() => {
    if (status === 'authenticated' && !pending) router.replace(next)
  }, [status, pending, next, router])

  function update(field: keyof typeof values) {
    return (event: React.ChangeEvent<HTMLInputElement>) => {
      setValues((current) => ({ ...current, [field]: event.target.value }))
      if (errors[field]) setErrors((current) => ({ ...current, [field]: undefined }))
    }
  }

  function validate(): Errors {
    return {
      first_name: validateName(values.first_name, 'First name'),
      last_name: validateName(values.last_name, 'Last name'),
      email: validateEmail(values.email),
      phone: validatePhone(values.phone),
      password: password ? undefined : 'Create a password.',
      confirm: !confirm ? 'Confirm your password.' : confirm !== password ? 'Passwords don’t match.' : undefined,
    }
  }

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return

    const nextErrors = validate()
    setErrors(nextErrors)
    setFormError(null)
    if (Object.values(nextErrors).some(Boolean)) return

    setPending(true)
    try {
      await register({
        email: values.email.trim(),
        password,
        first_name: values.first_name.trim(),
        last_name: values.last_name.trim(),
        phone: values.phone.trim() || null,
      })
      router.replace(next)
    } catch (error) {
      setPassword('')
      setConfirm('')
      if (error instanceof ApiError) {
        if (error.status === 400) {
          setErrors({
            first_name: error.field('first_name'),
            last_name: error.field('last_name'),
            email: error.field('email'),
            phone: error.field('phone'),
            password: error.fieldErrors.password?.join(' '),
          })
          setFormError(error.detail ?? 'Please fix the highlighted fields.')
        } else setFormError(error.message)
      } else {
        setFormError('Something went wrong. Please try again.')
      }
      setPending(false)
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <FormAlert message={formError} />
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-5">
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField
            label="First name"
            name="given-name"
            autoComplete="given-name"
            maxLength={100}
            optional
            value={values.first_name}
            onChange={update('first_name')}
            error={errors.first_name}
          />
          <FormField
            label="Last name"
            name="family-name"
            autoComplete="family-name"
            maxLength={100}
            optional
            value={values.last_name}
            onChange={update('last_name')}
            error={errors.last_name}
          />
        </div>
        <FormField
          label="Email"
          type="email"
          name="email"
          autoComplete="email"
          inputMode="email"
          placeholder="you@example.com"
          value={values.email}
          onChange={update('email')}
          error={errors.email}
          required
        />
        <FormField
          label="Mobile number"
          type="tel"
          name="phone"
          autoComplete="tel"
          inputMode="tel"
          placeholder="+919876543210"
          maxLength={16}
          optional
          hint="Include your country code. We'll use it for order updates."
          value={values.phone}
          onChange={update('phone')}
          error={errors.phone}
        />
        <PasswordField
          label="Password"
          name="new-password"
          autoComplete="new-password"
          maxLength={128}
          hint="Avoid common passwords or anything close to your name or email."
          value={password}
          onChange={(event) => {
            setPassword(event.target.value)
            if (errors.password) setErrors((current) => ({ ...current, password: undefined }))
          }}
          error={errors.password}
          required
        />
        <PasswordField
          label="Confirm password"
          name="confirm-password"
          autoComplete="new-password"
          maxLength={128}
          value={confirm}
          onChange={(event) => {
            setConfirm(event.target.value)
            if (errors.confirm) setErrors((current) => ({ ...current, confirm: undefined }))
          }}
          error={errors.confirm}
          required
        />

        <SubmitButton pending={pending} pendingLabel="Creating account…">
          Create account
        </SubmitButton>
        <p className="text-xs leading-relaxed text-muted-foreground">
          {'By creating an account you agree to the SLICKO '}
          <Link href="/terms" className="text-foreground underline underline-offset-4">
            Terms
          </Link>
          {' and '}
          <Link href="/privacy" className="text-foreground underline underline-offset-4">
            Privacy policy
          </Link>
          .
        </p>
      </form>
    </div>
  )
}

export function RegisterForm() {
  const [method, setMethod] = useState<AuthMethod>('email')

  return (
    <div className="flex flex-col gap-6">
      <MethodTabs value={method} onChange={setMethod} prefix="register" label="Sign-up method" />
      <div role="tabpanel" id={panelId('register')} aria-labelledby={tabId('register', method)}>
        {method === 'phone' ? <PhoneOtpFlow purpose="signup" /> : <EmailRegisterForm />}
      </div>
    </div>
  )
}
