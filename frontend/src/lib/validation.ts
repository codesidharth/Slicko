// Mirrors backend/apps/accounts/validators.py. Keep the two in sync.
export const E164 = /^\+[1-9]\d{7,14}$/
export const INDIAN_MOBILE = /^[6-9]\d{9}$/
export const POSTAL_CODE = /^[1-9]\d{5}$/
export const GSTIN = /^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function validateEmail(value: string): string | undefined {
  const email = value.trim()
  if (!email) return 'Enter your email address.'
  if (email.length > 254 || !EMAIL.test(email)) return 'Enter a valid email address.'
}

export function validatePhone(value: string, required = false): string | undefined {
  const phone = value.trim()
  if (!phone) return required ? 'Enter a phone number.' : undefined
  if (!E164.test(phone)) return 'Include the country code, e.g. +919876543210.'
}

export function validateName(value: string, label: string): string | undefined {
  if (value.trim().length > 100) return `${label} must be 100 characters or fewer.`
}

/** E.164 as typed, or a 10-digit Indian mobile number (starts 6-9) turned into +91XXXXXXXXXX. `null` if invalid. */
export function normalizePhone(value: string): string | null {
  const cleaned = value.replace(/[\s-]/g, '')
  if (INDIAN_MOBILE.test(cleaned)) return `+91${cleaned}`
  if (E164.test(cleaned)) return cleaned
  return null
}

export const PHONE_HELP = 'Enter a 10-digit Indian mobile number (we add +91), or start with + and your country code.'

export function validateAddressPhone(value: string): string | undefined {
  if (!value.trim()) return 'Enter a phone number.'
  if (!normalizePhone(value)) return 'Enter a valid mobile number, e.g. 9876543210 or +919876543210.'
}

export function validatePostalCode(value: string): string | undefined {
  const code = value.trim()
  if (!code) return 'Enter a PIN code.'
  if (!POSTAL_CODE.test(code)) return 'PIN codes have exactly 6 digits and cannot start with 0.'
}

/** Optional. When given: 15-character GSTIN whose first two digits equal the state code. */
export function validateGstin(value: string, stateCode: string): string | undefined {
  const gstin = value.trim().toUpperCase()
  if (!gstin) return undefined
  if (!GSTIN.test(gstin)) return 'Enter a valid 15-character GSTIN.'
  if (stateCode && gstin.slice(0, 2) !== stateCode) {
    return `The first two digits of the GSTIN must match the state code (${stateCode}).`
  }
}

export function validateDateOfBirth(value: string): string | undefined {
  if (!value) return undefined
  const date = new Date(`${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return 'Enter a valid date.'
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  if (date > today) return 'Date of birth cannot be in the future.'
  const oldest = new Date(today)
  oldest.setFullYear(today.getFullYear() - 120)
  if (date < oldest) return 'Date of birth cannot be more than 120 years ago.'
}

export function dateInputBounds(): { min: string; max: string } {
  const today = new Date()
  const oldest = new Date(today)
  oldest.setFullYear(today.getFullYear() - 120)
  const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
  return { min: iso(oldest), max: iso(today) }
}

export interface PasswordCheck {
  id: string
  label: string
  met: boolean
  /** Required rules block submission; the others only raise the strength meter. */
  required: boolean
}

export function passwordChecks(password: string): PasswordCheck[] {
  return [
    { id: 'length', label: 'At least 8 characters', met: password.length >= 8, required: true },
    { id: 'numeric', label: 'Not only numbers', met: password.length > 0 && !/^\d+$/.test(password), required: true },
    { id: 'long', label: '12 or more characters is even better', met: password.length >= 12, required: false },
    {
      id: 'mix',
      label: 'Mix of letters, numbers and symbols',
      met: /[a-z]/i.test(password) && /\d/.test(password) && /[^a-z0-9]/i.test(password),
      required: false,
    },
  ]
}

export function validateNewPassword(password: string): string | undefined {
  if (!password) return 'Enter a new password.'
  if (password.length < 8) return 'Use at least 8 characters.'
  if (/^\d+$/.test(password)) return 'Use more than just numbers.'
  if (password.length > 128) return 'Use 128 characters or fewer.'
}

export function passwordStrength(password: string): { score: 0 | 1 | 2 | 3; label: string } {
  if (!password) return { score: 0, label: '' }
  const checks = passwordChecks(password)
  if (checks.some((check) => check.required && !check.met)) return { score: 1, label: 'Too weak' }
  const extras = checks.filter((check) => !check.required && check.met).length
  if (extras === 0) return { score: 2, label: 'Okay' }
  return { score: 3, label: 'Strong' }
}

export function validateConfirm(password: string, confirm: string): string | undefined {
  if (!confirm) return 'Confirm your new password.'
  if (confirm !== password) return 'Passwords don’t match.'
}
