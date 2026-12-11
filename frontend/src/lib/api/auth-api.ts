import type {
  AuthResponse,
  LoginPayload,
  MessageResponse,
  OtpPurpose,
  OtpSendResponse,
  OtpVerifyPayload,
  RegisterPayload,
  User,
} from '@/types/auth'
import { apiRequest } from './client'

export const authApi = {
  register(payload: RegisterPayload) {
    return apiRequest<AuthResponse>('/auth/register/', { method: 'POST', body: payload })
  },

  login(payload: LoginPayload) {
    return apiRequest<AuthResponse>('/auth/login/', {
      method: 'POST',
      body: { platform: 'web', ...payload },
    })
  },

  logout(refresh: string) {
    return apiRequest<void>('/auth/logout/', { method: 'POST', body: { refresh } })
  },

  me() {
    return apiRequest<User>('/auth/me/', { auth: true })
  },

  /** Always resolves with the same neutral message, whether or not the email has an account. */
  forgotPassword(email: string) {
    return apiRequest<MessageResponse>('/auth/password/forgot/', { method: 'POST', body: { email } })
  },

  resetPassword(token: string, newPassword: string) {
    return apiRequest<MessageResponse>('/auth/password/reset/', {
      method: 'POST',
      body: { token, new_password: newPassword },
    })
  },

  sendOtp(phone: string, purpose: OtpPurpose) {
    return apiRequest<OtpSendResponse>('/auth/otp/send/', { method: 'POST', body: { phone, purpose } })
  },

  verifyOtp(payload: OtpVerifyPayload) {
    return apiRequest<AuthResponse>('/auth/otp/verify/', {
      method: 'POST',
      body: { platform: 'web', ...payload },
    })
  },
}
