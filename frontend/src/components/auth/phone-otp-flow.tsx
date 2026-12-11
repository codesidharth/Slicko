import { useId, useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { FormAlert, SubmitButton } from '@/components/feedback/form-alert'
import { FieldError, FormField } from '@/components/forms/form-field'
import { OtpInput } from '@/components/forms/otp-input'
import { useAuth } from '@/context/auth-context'
import { authApi } from '@/lib/api/auth-api'
import { ApiError } from '@/lib/api/errors'
import { Link, useRouter, useSearchParams } from '@/lib/router'
import { describeDevice, safeNextPath } from '@/lib/navigation'
import { formatClock, useCountdown } from '@/lib/use-countdown'
import { normalizePhone, PHONE_HELP, validateAddressPhone } from '@/lib/validation'
import type { OtpPurpose } from '@/types/auth'

/** The server's resend gap is 60 s. A 429 with a wait this short means "a code was just sent", not a general rate limit. */
const RESEND_GAP_MAX_SECONDS = 60

function prettyPhone(e164: string) {
  const match = /^\+91(\d{5})(\d{5})$/.exec(e164)
  return match ? `+91 ${match[1]} ${match[2]}` : e164
}

/**
 * Phone + one-time-code sign-in (purpose "login") or sign-up (purpose "signup").
 * Step 1: number -> send code. Step 2: 6-digit code (auto-submits when complete), 60 s resend timer.
 */
export function PhoneOtpFlow({ purpose }: { purpose: OtpPurpose }) {
  const router = useRouter()
  const searchParams = useSearchParams()
  const next = safeNextPath(searchParams.get('next'))
  const { loginWithTokens } = useAuth()
  const ids = useId()

  const [step, setStep] = useState<'phone' | 'code'>('phone')
  const [phoneInput, setPhoneInput] = useState('')
  const [phone, setPhone] = useState('') // E.164 the code was requested for
  const [phoneError, setPhoneError] = useState<string | undefined>()
  const [formError, setFormError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [code, setCode] = useState('')
  const [codeError, setCodeError] = useState<string | undefined>()
  const [codeBoxes, setCodeBoxes] = useState(0) // bump to remount the boxes (re-focuses the first one)
  const [remember, setRemember] = useState(false)
  const [sending, setSending] = useState(false)
  const [verifying, setVerifying] = useState(false)
  const [expiryKnown, setExpiryKnown] = useState(false)
  const resend = useCountdown()
  const expiry = useCountdown()

  const normalized = normalizePhone(phoneInput)
  const expired = expiryKnown && expiry.remaining === 0

  async function requestCode(target: string, resending: boolean) {
    setSending(true)
    setFormError(null)
    setPhoneError(undefined)
    try {
      const response = await authApi.sendOtp(target, purpose)
      resend.start(response.resend_in)
      expiry.start(response.expires_in)
      setExpiryKnown(true)
      setPhone(target)
      setCode('')
      setCodeError(undefined)
      setCodeBoxes((count) => count + 1)
      setNotice(
        resending
          ? 'We sent you a new code. The previous one no longer works.'
          : `We sent a 6-digit code to ${prettyPhone(target)}. If it doesn't arrive, check the number and request a new code.`,
      )
      setStep('code')
    } catch (error) {
      if (!(error instanceof ApiError)) {
        setFormError('Something went wrong. Please try again.')
      } else if (error.isThrottled && error.retryAfter !== null && error.retryAfter <= RESEND_GAP_MAX_SECONDS) {
        // A code went out a moment ago: let the user type it, and count down to the next allowed send.
        resend.start(error.retryAfter)
        setExpiryKnown(false)
        setPhone(target)
        setCode('')
        setCodeBoxes((count) => count + 1)
        setNotice('A code was sent a moment ago. Enter it below, or request another when the timer ends.')
        setStep('code')
      } else if (error.field('phone')) {
        setPhoneError(error.field('phone'))
        setStep('phone')
      } else {
        setFormError(error.message)
      }
    } finally {
      setSending(false)
    }
  }

  function onSendSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (sending) return
    const problem = validateAddressPhone(phoneInput)
    setPhoneError(problem)
    if (problem || !normalized) return
    void requestCode(normalized, false)
  }

  async function verify(value: string) {
    if (verifying || value.length !== 6 || expired) return
    setVerifying(true)
    setCodeError(undefined)
    setFormError(null)
    try {
      const result = await authApi.verifyOtp({ phone, purpose, code: value, device_name: describeDevice() })
      loginWithTokens(result, purpose === 'login' && remember)
      router.replace(next)
    } catch (error) {
      if (!(error instanceof ApiError)) {
        setFormError('Something went wrong. Please try again.')
      } else if (error.field('code')) {
        setCodeError(error.field('code'))
        setCode('')
        setCodeBoxes((count) => count + 1)
      } else if (error.field('phone')) {
        // Sign-up only: the number got registered in the meantime.
        setPhoneError(error.field('phone'))
        setStep('phone')
      } else {
        setFormError(error.message)
      }
      setVerifying(false)
    }
  }

  function changeNumber() {
    setStep('phone')
    setCode('')
    setCodeError(undefined)
    setFormError(null)
    setNotice(null)
  }

  if (step === 'phone') {
    return (
      <form noValidate onSubmit={onSendSubmit} className="flex flex-col gap-5">
        <FormAlert message={formError} />
        <div className="flex flex-col gap-2">
          <FormField
            label="Mobile number"
            type="tel"
            name="phone"
            autoComplete="tel"
            inputMode="tel"
            placeholder="98765 43210"
            maxLength={20}
            hint={PHONE_HELP}
            value={phoneInput}
            onChange={(event) => {
              setPhoneInput(event.target.value)
              if (phoneError) setPhoneError(undefined)
            }}
            error={phoneError}
            disabled={sending}
            required
            autoFocus
          />
          <p className="min-h-5 text-xs text-muted-foreground" aria-live="polite">
            {normalized ? `We'll send the code to ${prettyPhone(normalized)}.` : ''}
          </p>
          {purpose === 'signup' && phoneError?.includes('already exists') && (
            <Link href="/login" className="text-sm font-medium text-foreground underline underline-offset-4">
              Sign in with this number instead
            </Link>
          )}
        </div>
        <SubmitButton pending={sending} pendingLabel="Sending code…">
          Send code
        </SubmitButton>
        <p className="text-xs leading-relaxed text-muted-foreground">
          {purpose === 'signup'
            ? 'We will text you a one-time code to create your account. Message and data rates may apply.'
            : 'We will text you a one-time code. No password needed.'}
        </p>
      </form>
    )
  }

  const errorId = `${ids}-code-error`
  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void verify(code)
      }}
      className="flex flex-col gap-5"
    >
      <button
        type="button"
        onClick={changeNumber}
        disabled={verifying}
        className="inline-flex w-fit items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground disabled:opacity-60"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        {`Change number (${prettyPhone(phone)})`}
      </button>

      <FormAlert tone="info" message={notice} />
      <FormAlert message={formError} />
      <FormAlert message={expired ? 'This code has expired. Request a new one.' : null} />

      <div className="flex flex-col gap-3">
        <p id={`${ids}-label`} className="text-sm font-medium text-foreground">
          Enter the 6-digit code
        </p>
        <OtpInput
          key={codeBoxes}
          value={code}
          onChange={(value) => {
            setCode(value)
            if (codeError) setCodeError(undefined)
          }}
          onComplete={(value) => void verify(value)}
          disabled={verifying || expired}
          invalid={Boolean(codeError)}
          describedBy={codeError ? errorId : undefined}
          autoFocus
        />
        <FieldError id={errorId} message={codeError} />
        <p className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground" aria-live="off">
          <span>{expiryKnown && !expired ? `Code expires in ${formatClock(expiry.remaining)}` : expired ? 'Code expired' : ' '}</span>
          <button
            type="button"
            onClick={() => void requestCode(phone, true)}
            disabled={resend.remaining > 0 || sending || verifying}
            className="font-medium text-primary underline-offset-4 hover:underline disabled:cursor-not-allowed disabled:text-muted-foreground disabled:no-underline"
          >
            {sending ? 'Sending…' : resend.remaining > 0 ? `Resend code in ${formatClock(resend.remaining)}` : 'Resend code'}
          </button>
        </p>
      </div>

      {purpose === 'login' && (
        <label className="flex cursor-pointer items-start gap-3 text-sm text-foreground">
          <input
            type="checkbox"
            checked={remember}
            onChange={(event) => setRemember(event.target.checked)}
            className="mt-0.5 size-4 rounded accent-primary"
          />
          <span className="flex flex-col gap-0.5">
            Keep me signed in on this device
            <span className="text-xs text-muted-foreground">Avoid on shared computers.</span>
          </span>
        </label>
      )}

      <SubmitButton pending={verifying} pendingLabel="Verifying…" disabled={code.length !== 6 || expired}>
        {purpose === 'signup' ? 'Verify and create account' : 'Verify and sign in'}
      </SubmitButton>
    </form>
  )
}
