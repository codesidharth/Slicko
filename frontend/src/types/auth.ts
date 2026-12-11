export type UserRole = 'customer' | 'seller' | 'staff' | 'admin'
export type Gender = 'male' | 'female' | 'other' | 'undisclosed'

export interface User {
  id: string
  /** `null` for accounts created with phone + OTP. */
  email: string | null
  phone: string | null
  first_name: string
  last_name: string
  avatar_url: string | null
  date_of_birth: string | null
  gender: Gender | null
  role: UserRole
  email_verified_at: string | null
  phone_verified_at: string | null
  created_at: string
  /** `false` for phone/OTP-only accounts (no password to confirm or change). */
  has_password: boolean
}

export interface AuthResponse {
  user: User
  access: string
  refresh: string
}

export interface TokenPair {
  access: string
  refresh: string
}

export interface RegisterPayload {
  email: string
  password: string
  first_name?: string
  last_name?: string
  phone?: string | null
}

export interface LoginPayload {
  email: string
  password: string
  platform?: 'web' | 'android' | 'ios'
  device_name?: string
}

/** Editable profile fields. `avatar: null` removes the picture. Only send what changed. */
export interface ProfilePatch {
  first_name?: string
  last_name?: string
  date_of_birth?: string | null
  gender?: Gender | null
  avatar?: File | null
}

export interface ChangePasswordPayload {
  old_password: string
  new_password: string
  refresh: string
}

export interface MessageResponse {
  detail: string
}

export type OtpPurpose = 'signup' | 'login'

export interface OtpSendResponse extends MessageResponse {
  /** Seconds the code stays valid. */
  expires_in: number
  /** Seconds before another code may be requested. */
  resend_in: number
}

export interface OtpVerifyPayload {
  phone: string
  purpose: OtpPurpose
  code: string
  platform?: 'web' | 'android' | 'ios'
  device_name?: string
}
