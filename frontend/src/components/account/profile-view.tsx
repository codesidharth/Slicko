import { useEffect, useRef, useState } from 'react'
import { BadgeCheck, CircleDashed, ImagePlus, Trash2, Undo2 } from 'lucide-react'
import { toast } from 'sonner'
import { ApiErrorState } from '@/components/feedback/api-error-state'
import { ConfirmDialog } from '@/components/feedback/confirm-dialog'
import { FormAlert, SubmitButton } from '@/components/feedback/form-alert'
import { FieldError, FormField, PasswordField } from '@/components/forms/form-field'
import { SelectField } from '@/components/forms/select-field'
import { Reveal } from '@/components/motion/reveal'
import { Skeleton } from '@/components/ui/skeleton'
import { useAuth } from '@/context/auth-context'
import { accountApi } from '@/lib/api/account-api'
import { ApiError } from '@/lib/api/errors'
import { focusFirstInvalid } from '@/lib/focus'
import { useRouter } from '@/lib/router'
import { dateInputBounds, validateDateOfBirth, validateName } from '@/lib/validation'
import type { Gender, ProfilePatch, User } from '@/types/auth'
import { UserAvatar } from './user-avatar'

const AVATAR_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const AVATAR_MAX_BYTES = 2 * 1024 * 1024

const genderOptions: { value: Gender; label: string }[] = [
  { value: 'female', label: 'Female' },
  { value: 'male', label: 'Male' },
  { value: 'other', label: 'Other' },
  { value: 'undisclosed', label: 'Prefer not to say' },
]

const roleLabels = { customer: 'Customer', seller: 'Seller', staff: 'Staff', admin: 'Admin' } as const

function Verification({ verifiedAt }: { verifiedAt: string | null }) {
  return verifiedAt ? (
    <span className="inline-flex items-center gap-1 text-xs text-success">
      <BadgeCheck className="size-3.5" aria-hidden="true" />
      Verified
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
      <CircleDashed className="size-3.5" aria-hidden="true" />
      Not verified
    </span>
  )
}

function ProfileSkeleton() {
  return (
    <div className="flex flex-col gap-6" aria-busy="true" aria-label="Loading your profile">
      <div className="flex items-center gap-5 rounded-3xl border border-border bg-card p-6">
        <Skeleton className="size-20 rounded-3xl" />
        <div className="flex flex-col gap-2">
          <Skeleton className="h-4 w-40" />
          <Skeleton className="h-9 w-32 rounded-full" />
        </div>
      </div>
      <div className="grid gap-5 rounded-3xl border border-border bg-card p-6 sm:grid-cols-2">
        {[0, 1, 2, 3].map((key) => (
          <div key={key} className="flex flex-col gap-2">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-12 w-full rounded-xl" />
          </div>
        ))}
      </div>
      <Skeleton className="h-36 w-full rounded-3xl" />
    </div>
  )
}

type FieldName = 'first_name' | 'last_name' | 'date_of_birth' | 'gender' | 'avatar'
type Errors = Partial<Record<FieldName, string>>

function ProfileForm({ user }: { user: User }) {
  const { updateUser } = useAuth()
  const formRef = useRef<HTMLFormElement>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  const [values, setValues] = useState({
    first_name: user.first_name,
    last_name: user.last_name,
    date_of_birth: user.date_of_birth ?? '',
    gender: (user.gender ?? '') as Gender | '',
  })
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [removeAvatar, setRemoveAvatar] = useState(false)
  const [errors, setErrors] = useState<Errors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const bounds = dateInputBounds()

  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview)
    },
    [preview],
  )

  const baseline = {
    first_name: user.first_name,
    last_name: user.last_name,
    date_of_birth: user.date_of_birth ?? '',
    gender: user.gender ?? '',
  }
  const textChanged =
    values.first_name.trim() !== baseline.first_name ||
    values.last_name.trim() !== baseline.last_name ||
    values.date_of_birth !== baseline.date_of_birth ||
    values.gender !== baseline.gender
  const dirty = textChanged || file !== null || removeAvatar

  function setField<K extends keyof typeof values>(key: K, value: (typeof values)[K]) {
    setValues((current) => ({ ...current, [key]: value }))
    if (errors[key]) setErrors((current) => ({ ...current, [key]: undefined }))
  }

  function pickFile(event: React.ChangeEvent<HTMLInputElement>) {
    const picked = event.target.files?.[0]
    event.target.value = '' // lets the same file be chosen again later
    if (!picked) return
    if (!AVATAR_TYPES.includes(picked.type)) {
      setErrors((current) => ({ ...current, avatar: 'Choose a JPEG, PNG or WebP image.' }))
      return
    }
    if (picked.size > AVATAR_MAX_BYTES) {
      setErrors((current) => ({ ...current, avatar: 'The image must be 2 MB or smaller.' }))
      return
    }
    setErrors((current) => ({ ...current, avatar: undefined }))
    setFile(picked)
    setPreview(URL.createObjectURL(picked))
    setRemoveAvatar(false)
  }

  function discardPicked() {
    setFile(null)
    setPreview(null)
  }

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending || !dirty) return

    const nextErrors: Errors = {
      first_name: validateName(values.first_name, 'First name'),
      last_name: validateName(values.last_name, 'Last name'),
      date_of_birth: validateDateOfBirth(values.date_of_birth),
      avatar: errors.avatar,
    }
    setErrors(nextErrors)
    setFormError(null)
    if (Object.values(nextErrors).some(Boolean)) {
      focusFirstInvalid(formRef.current)
      return
    }

    const patch: ProfilePatch = {}
    if (values.first_name.trim() !== baseline.first_name) patch.first_name = values.first_name.trim()
    if (values.last_name.trim() !== baseline.last_name) patch.last_name = values.last_name.trim()
    if (values.date_of_birth !== baseline.date_of_birth) patch.date_of_birth = values.date_of_birth || null
    if (values.gender !== baseline.gender) patch.gender = values.gender || null
    if (file) patch.avatar = file
    else if (removeAvatar) patch.avatar = null

    setPending(true)
    try {
      const updated = await accountApi.updateProfile(patch)
      updateUser(updated)
      setValues({
        first_name: updated.first_name,
        last_name: updated.last_name,
        date_of_birth: updated.date_of_birth ?? '',
        gender: (updated.gender ?? '') as Gender | '',
      })
      discardPicked()
      setRemoveAvatar(false)
      toast.success('Profile updated.')
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.isUnauthorized) return // the session guard sends the user to sign in
        setErrors({
          first_name: error.field('first_name'),
          last_name: error.field('last_name'),
          date_of_birth: error.field('date_of_birth'),
          gender: error.field('gender'),
          avatar: error.field('avatar'),
        })
        const mapped = ['first_name', 'last_name', 'date_of_birth', 'gender', 'avatar'].some((key) => error.field(key))
        setFormError(error.detail ?? (mapped ? 'Please fix the highlighted fields.' : error.message))
        focusFirstInvalid(formRef.current)
      } else {
        setFormError('Something went wrong. Please try again.')
      }
    } finally {
      setPending(false)
    }
  }

  const shownAvatar = removeAvatar ? null : (preview ?? user.avatar_url)
  const hasAvatar = Boolean(shownAvatar)

  return (
    <form ref={formRef} noValidate onSubmit={onSubmit} className="flex flex-col gap-6">
      <FormAlert message={formError} />

      <Reveal delay={0.04} className="flex flex-col gap-5 rounded-3xl border border-border bg-card p-6 sm:flex-row sm:items-center">
        <UserAvatar user={user} src={shownAvatar} className="size-20 rounded-3xl" textClassName="text-2xl" />
        <div className="flex flex-1 flex-col gap-3">
          <div className="flex flex-col gap-0.5">
            <p className="text-sm font-medium text-foreground">Profile photo</p>
            <p id="avatar-hint" className="text-xs text-muted-foreground">
              JPEG, PNG or WebP, up to 2 MB.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={fileRef}
              type="file"
              accept={AVATAR_TYPES.join(',')}
              onChange={pickFile}
              disabled={pending}
              className="sr-only"
              tabIndex={-1}
              aria-hidden="true"
            />
            <button
              type="button"
              disabled={pending}
              onClick={() => fileRef.current?.click()}
              aria-describedby="avatar-hint"
              className="inline-flex h-10 items-center gap-2 rounded-full border border-border bg-background px-4 text-sm font-medium text-foreground transition-colors hover:bg-muted disabled:opacity-60"
            >
              <ImagePlus className="size-4" aria-hidden="true" />
              {hasAvatar ? 'Change photo' : 'Upload photo'}
            </button>
            {hasAvatar && (
              <button
                type="button"
                disabled={pending}
                onClick={() => {
                  discardPicked()
                  if (user.avatar_url) setRemoveAvatar(true)
                }}
                className="inline-flex h-10 items-center gap-2 rounded-full px-4 text-sm text-muted-foreground transition-colors hover:bg-muted hover:text-foreground disabled:opacity-60"
              >
                <Trash2 className="size-4" aria-hidden="true" />
                Remove
              </button>
            )}
            {removeAvatar && (
              <button
                type="button"
                disabled={pending}
                onClick={() => setRemoveAvatar(false)}
                className="inline-flex h-10 items-center gap-2 rounded-full px-4 text-sm text-primary hover:bg-accent disabled:opacity-60"
              >
                <Undo2 className="size-4" aria-hidden="true" />
                Keep current photo
              </button>
            )}
          </div>
          {file && <p className="text-xs text-muted-foreground">{`New photo selected: ${file.name}. It is saved when you press Save changes.`}</p>}
          {removeAvatar && <p className="text-xs text-muted-foreground">Your photo will be removed when you press Save changes.</p>}
          <FieldError id="avatar-error" message={errors.avatar} />
        </div>
      </Reveal>

      <Reveal delay={0.08} className="flex flex-col gap-5 rounded-3xl border border-border bg-card p-6">
        <fieldset disabled={pending} className="grid min-w-0 gap-5 sm:grid-cols-2">
          <legend className="sr-only">Personal details</legend>
          <FormField
            label="First name"
            name="given-name"
            autoComplete="given-name"
            maxLength={100}
            value={values.first_name}
            onChange={(event) => setField('first_name', event.target.value)}
            error={errors.first_name}
          />
          <FormField
            label="Last name"
            name="family-name"
            autoComplete="family-name"
            maxLength={100}
            value={values.last_name}
            onChange={(event) => setField('last_name', event.target.value)}
            error={errors.last_name}
          />
          <FormField
            label="Date of birth"
            type="date"
            name="bday"
            autoComplete="bday"
            optional
            min={bounds.min}
            max={bounds.max}
            value={values.date_of_birth}
            onChange={(event) => setField('date_of_birth', event.target.value)}
            error={errors.date_of_birth}
          />
          <SelectField
            label="Gender"
            optional
            value={values.gender}
            onChange={(event) => setField('gender', event.target.value as Gender | '')}
            error={errors.gender}
          >
            <option value="">Not set</option>
            {genderOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </SelectField>
        </fieldset>
        <SubmitButton pending={pending} pendingLabel="Saving…" disabled={!dirty} className="sm:w-fit sm:self-end">
          Save changes
        </SubmitButton>
      </Reveal>
    </form>
  )
}

function DeactivateSection({ user }: { user: User }) {
  const { logout } = useAuth()
  const router = useRouter()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [passwordError, setPasswordError] = useState<string | undefined>()
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  function close() {
    setOpen(false)
    setPassword('')
    setPasswordError(undefined)
    setError(null)
  }

  async function confirm() {
    if (user.has_password && !password) {
      setPasswordError('Enter your password to confirm.')
      return
    }
    setPending(true)
    setError(null)
    setPasswordError(undefined)
    try {
      await accountApi.deactivate(user.has_password ? password : undefined)
      toast.success('Your account has been deactivated.')
      router.replace('/') // leave the account area first so the sign-in guard does not redirect
      await logout()
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.isUnauthorized) return
        const fieldMessage = err.field('password')
        if (fieldMessage) setPasswordError(fieldMessage)
        else setError(err.message)
      } else {
        setError('Something went wrong. Please try again.')
      }
      setPending(false)
    }
  }

  return (
    <Reveal delay={0.12}>
      <section aria-labelledby="danger-title" className="flex flex-col gap-4 rounded-3xl border border-destructive/30 bg-destructive/[0.04] p-6">
        <div className="flex flex-col gap-1">
          <h2 id="danger-title" className="text-base font-semibold text-destructive">
            Danger zone
          </h2>
          <p className="text-sm leading-relaxed text-muted-foreground">
            Deactivating closes your account and signs you out on every device. You won&apos;t be able to sign in again; contact SLICKO
            support if you change your mind.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="h-11 w-fit rounded-full border border-destructive/40 bg-card px-5 text-sm font-medium text-destructive transition-colors hover:bg-destructive hover:text-primary-foreground"
        >
          Deactivate account
        </button>
      </section>

      <ConfirmDialog
        open={open}
        title="Deactivate your account?"
        description={
          user.has_password
            ? 'This signs you out everywhere and closes your account. Confirm it with your password.'
            : 'This signs you out everywhere and closes your account.'
        }
        confirmLabel="Deactivate account"
        pendingLabel="Deactivating…"
        destructive
        pending={pending}
        error={error}
        onConfirm={confirm}
        onCancel={close}
      >
        {user.has_password && (
          <PasswordField
            label="Password"
            name="current-password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => {
              setPassword(event.target.value)
              setPasswordError(undefined)
            }}
            error={passwordError}
            autoFocus
          />
        )}
      </ConfirmDialog>
    </Reveal>
  )
}

export function ProfileView() {
  const { user, updateUser } = useAuth()
  const [ready, setReady] = useState(false)
  const [loadError, setLoadError] = useState<unknown>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    accountApi
      .getProfile(controller.signal)
      .then((fresh) => {
        updateUser(fresh)
        setReady(true)
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setLoadError(error)
      })
    return () => controller.abort()
  }, [attempt, updateUser])

  if (!user) return null

  return (
    <div className="flex flex-col gap-8">
      <Reveal className="flex flex-col gap-2">
        <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">Profile</p>
        <h1 className="text-3xl font-semibold tracking-tight text-foreground md:text-4xl">Your details</h1>
      </Reveal>

      {loadError !== null ? (
        <ApiErrorState
          error={loadError}
          onRetry={() => {
            setLoadError(null)
            setAttempt((count) => count + 1)
          }}
        />
      ) : !ready ? (
        <ProfileSkeleton />
      ) : (
        <>
          <ProfileForm user={user} />

          <Reveal delay={0.1}>
            <dl className="divide-y divide-border overflow-hidden rounded-3xl border border-border bg-card">
              <div className="px-6 py-4 text-sm text-muted-foreground">
                Your sign-in details can&apos;t be edited here. Contact SLICKO support to change your email or mobile number.
              </div>
              {[
                {
                  label: 'Email',
                  value: user.email ?? 'Not added',
                  extra: user.email ? <Verification verifiedAt={user.email_verified_at} /> : null,
                },
                {
                  label: 'Mobile',
                  value: user.phone ?? 'Not added',
                  extra: user.phone ? <Verification verifiedAt={user.phone_verified_at} /> : null,
                },
                { label: 'Account type', value: roleLabels[user.role] ?? user.role, extra: null },
              ].map((row) => (
                <div key={row.label} className="flex flex-col gap-1 px-6 py-5 sm:flex-row sm:items-center sm:gap-6">
                  <dt className="text-sm text-muted-foreground sm:w-40">{row.label}</dt>
                  <dd className="flex flex-1 flex-wrap items-center justify-between gap-2 text-sm font-medium break-all text-foreground">
                    {row.value}
                    {row.extra}
                  </dd>
                </div>
              ))}
            </dl>
          </Reveal>

          <DeactivateSection user={user} />
        </>
      )}
    </div>
  )
}
