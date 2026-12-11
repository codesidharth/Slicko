import { useId, useRef, useState } from 'react'
import { FieldError, FormField, inputClassName } from '@/components/forms/form-field'
import { SelectField } from '@/components/forms/select-field'
import { inputToPayload } from './address-helpers'
import { FormAlert, SubmitButton } from '@/components/feedback/form-alert'
import { ApiError } from '@/lib/api/errors'
import { focusFirstInvalid } from '@/lib/focus'
import { findGstState, GST_STATES } from '@/lib/gst-states'
import { cn } from '@/lib/utils'
import {
  PHONE_HELP,
  validateAddressPhone,
  validateGstin,
  validatePostalCode,
} from '@/lib/validation'
import type { AddressInput, AddressPayload, AddressType } from '@/types/address'

type Errors = Partial<Record<keyof AddressInput, string>>

function validate(values: AddressInput): Errors {
  const required = (value: string, message: string, max: number, label: string) =>
    !value.trim() ? message : value.trim().length > max ? `${label} must be ${max} characters or fewer.` : undefined
  const optionalMax = (value: string, max: number, label: string) =>
    value.trim().length > max ? `${label} must be ${max} characters or fewer.` : undefined

  return {
    full_name: required(values.full_name, 'Enter the recipient’s full name.', 150, 'Name'),
    phone: validateAddressPhone(values.phone),
    line1: required(values.line1, 'Enter the house, building or street.', 255, 'Address line 1'),
    line2: optionalMax(values.line2, 255, 'Address line 2'),
    landmark: optionalMax(values.landmark, 255, 'Landmark'),
    city: required(values.city, 'Enter a city.', 100, 'City'),
    state_code: values.state_code ? undefined : 'Choose a state.',
    postal_code: validatePostalCode(values.postal_code),
    label: optionalMax(values.label, 50, 'Label'),
    delivery_instructions: optionalMax(values.delivery_instructions, 500, 'Instructions'),
    gstin: validateGstin(values.gstin, values.state_code),
  }
}

const types: { value: AddressType; label: string }[] = [
  { value: 'both', label: 'Shipping & billing' },
  { value: 'shipping', label: 'Shipping only' },
  { value: 'billing', label: 'Billing only' },
]

const FIELD_KEYS: (keyof AddressInput)[] = [
  'label', 'full_name', 'phone', 'line1', 'line2', 'landmark', 'city', 'state', 'state_code',
  'postal_code', 'address_type', 'delivery_instructions', 'gstin',
]

/** Server errors arrive per field; `state` and `state_code` share one control. */
function serverErrors(error: ApiError): Errors {
  const next: Errors = {}
  for (const key of FIELD_KEYS) {
    const message = error.fieldErrors[key]?.join(' ')
    if (message) next[key] = message
  }
  if (next.state && !next.state_code) next.state_code = next.state
  return next
}

export function AddressForm({
  initial,
  onSubmit,
  submitLabel,
}: {
  initial: AddressInput
  /** Calls the API. Throw the ApiError to show it here; resolve to finish (the parent closes the sheet). */
  onSubmit: (payload: AddressPayload) => Promise<void>
  submitLabel: string
}) {
  const [values, setValues] = useState<AddressInput>(initial)
  const [errors, setErrors] = useState<Errors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const formRef = useRef<HTMLFormElement>(null)
  const notesId = useId()

  function set<K extends keyof AddressInput>(key: K, value: AddressInput[K]) {
    setValues((current) => ({ ...current, [key]: value }))
    if (errors[key]) setErrors((current) => ({ ...current, [key]: undefined }))
  }

  const text = (key: keyof AddressInput) => ({
    value: values[key],
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => set(key, event.target.value as never),
    error: errors[key],
  })

  const unknownState = values.state_code !== '' && !findGstState(values.state_code)

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const nextErrors = validate(values)
    setErrors(nextErrors)
    setFormError(null)
    if (Object.values(nextErrors).some(Boolean)) {
      focusFirstInvalid(formRef.current)
      return
    }
    setPending(true)
    try {
      await onSubmit(inputToPayload(values))
    } catch (error) {
      if (error instanceof ApiError) {
        const fromServer = serverErrors(error)
        setErrors(fromServer)
        const unmapped = Object.keys(error.fieldErrors).filter((key) => !FIELD_KEYS.includes(key as keyof AddressInput))
        setFormError(
          error.detail ??
            (unmapped.length ? error.fieldErrors[unmapped[0]][0] : Object.keys(fromServer).length ? 'Please fix the highlighted fields.' : error.message),
        )
        focusFirstInvalid(formRef.current)
      } else {
        setFormError('Something went wrong. Please try again.')
      }
    } finally {
      setPending(false)
    }
  }

  return (
    <form ref={formRef} noValidate onSubmit={handleSubmit} className="flex flex-col gap-5">
      <FormAlert message={formError} />
      <fieldset disabled={pending} className="flex min-w-0 flex-col gap-5">
        <fieldset className="flex flex-col gap-3">
          <legend className="mb-3 text-sm font-medium text-foreground">Use this address for</legend>
          <div className="grid grid-cols-3 gap-1 rounded-xl bg-muted p-1">
            {types.map((type) => (
              <label
                key={type.value}
                className={cn(
                  'flex h-10 cursor-pointer items-center justify-center rounded-lg px-2 text-center text-xs font-medium transition-colors has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary sm:text-sm',
                  values.address_type === type.value ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                <input
                  type="radio"
                  name="address_type"
                  value={type.value}
                  checked={values.address_type === type.value}
                  onChange={() => set('address_type', type.value)}
                  className="sr-only"
                />
                {type.label}
              </label>
            ))}
          </div>
          <FieldError id="address-type-error" message={errors.address_type} />
        </fieldset>

        <FormField label="Label" placeholder="Home, Office, Mom’s place" optional maxLength={50} {...text('label')} />
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField label="Full name" autoComplete="name" maxLength={150} required {...text('full_name')} />
          <FormField
            label="Phone"
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            placeholder="9876543210"
            maxLength={20}
            required
            hint={PHONE_HELP}
            {...text('phone')}
          />
        </div>
        <FormField label="Address line 1" autoComplete="address-line1" placeholder="Flat, house no., building" maxLength={255} required {...text('line1')} />
        <FormField label="Address line 2" autoComplete="address-line2" placeholder="Area, street, sector" optional maxLength={255} {...text('line2')} />
        <FormField label="Landmark" optional maxLength={255} {...text('landmark')} />
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField label="City" autoComplete="address-level2" maxLength={100} required {...text('city')} />
          <SelectField
            label="State"
            autoComplete="address-level1"
            required
            value={values.state_code}
            error={errors.state_code}
            onChange={(event) => {
              const state = findGstState(event.target.value)
              setValues((current) => ({ ...current, state_code: event.target.value, state: state?.name ?? '' }))
              if (errors.state_code || errors.state) setErrors((current) => ({ ...current, state_code: undefined, state: undefined }))
            }}
          >
            <option value="">Choose a state</option>
            {unknownState && <option value={values.state_code}>{`${values.state} (${values.state_code})`}</option>}
            {GST_STATES.map((state) => (
              <option key={state.code} value={state.code}>
                {state.name}
              </option>
            ))}
          </SelectField>
        </div>
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField
            label="PIN code"
            autoComplete="postal-code"
            inputMode="numeric"
            maxLength={6}
            required
            hint="6 digits. Delivery is currently available within India."
            {...text('postal_code')}
          />
          <FormField
            label="GSTIN"
            optional
            maxLength={15}
            hint={values.state_code ? `For GST invoices. Must start with ${values.state_code}.` : 'For GST invoices on business purchases.'}
            value={values.gstin}
            onChange={(event) => set('gstin', event.target.value.toUpperCase())}
            error={errors.gstin}
          />
        </div>

        <div className="flex flex-col gap-2">
          <label htmlFor={notesId} className="flex items-baseline justify-between text-sm font-medium text-foreground">
            Delivery instructions
            <span className="text-xs font-normal text-muted-foreground">Optional</span>
          </label>
          <textarea
            id={notesId}
            rows={3}
            maxLength={500}
            placeholder="Gate code, preferred time, leave with security…"
            value={values.delivery_instructions}
            onChange={(event) => set('delivery_instructions', event.target.value)}
            aria-invalid={errors.delivery_instructions ? true : undefined}
            aria-describedby={errors.delivery_instructions ? `${notesId}-error` : undefined}
            className={cn(inputClassName, 'h-auto resize-none py-3')}
          />
          <FieldError id={`${notesId}-error`} message={errors.delivery_instructions} />
        </div>

        <p className="rounded-2xl bg-muted/60 px-4 py-3 text-xs leading-relaxed text-muted-foreground">
          Your first address becomes the default for shipping and billing. You can change defaults any time from the address list.
        </p>
      </fieldset>

      <SubmitButton pending={pending} pendingLabel="Saving…">
        {submitLabel}
      </SubmitButton>
    </form>
  )
}
