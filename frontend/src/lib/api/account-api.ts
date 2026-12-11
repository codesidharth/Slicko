import type { Address, AddressPayload } from '@/types/address'
import type { ChangePasswordPayload, MessageResponse, ProfilePatch, User } from '@/types/auth'
import { apiRequest } from './client'

/** JSON for text-only changes; multipart/form-data only when a new avatar file is included. */
function profileBody(patch: ProfilePatch): Record<string, unknown> | FormData {
  if (patch.avatar instanceof File) {
    const form = new FormData()
    for (const [key, value] of Object.entries(patch)) {
      if (key === 'avatar') form.append('avatar', value as File)
      else form.append(key, value === null ? '' : String(value)) // empty value clears date / gender
    }
    return form
  }
  return { ...patch }
}

export const accountApi = {
  getProfile(signal?: AbortSignal) {
    return apiRequest<User>('/auth/me/', { auth: true, signal })
  },

  /** Returns the updated user. Pass `avatar: null` to remove the picture. */
  updateProfile(patch: ProfilePatch) {
    return apiRequest<User>('/auth/me/', { method: 'PATCH', auth: true, body: profileBody(patch) })
  },

  /** `password` is required only when the account has one. Resolves with 204. */
  deactivate(password?: string) {
    return apiRequest<void>('/auth/me/deactivate/', {
      method: 'POST',
      auth: true,
      body: password ? { password } : {},
    })
  },

  changePassword(payload: ChangePasswordPayload) {
    return apiRequest<MessageResponse>('/auth/password/change/', { method: 'POST', auth: true, body: payload })
  },
}

export const addressApi = {
  list(signal?: AbortSignal) {
    return apiRequest<Address[]>('/auth/addresses/', { auth: true, signal })
  },

  create(payload: AddressPayload) {
    return apiRequest<Address>('/auth/addresses/', { method: 'POST', auth: true, body: payload })
  },

  update(id: string, payload: Partial<AddressPayload>) {
    return apiRequest<Address>(`/auth/addresses/${id}/`, { method: 'PATCH', auth: true, body: payload })
  },

  remove(id: string) {
    return apiRequest<void>(`/auth/addresses/${id}/`, { method: 'DELETE', auth: true })
  },

  setDefaultShipping(id: string) {
    return apiRequest<Address>(`/auth/addresses/${id}/set-default-shipping/`, { method: 'POST', auth: true })
  },

  setDefaultBilling(id: string) {
    return apiRequest<Address>(`/auth/addresses/${id}/set-default-billing/`, { method: 'POST', auth: true })
  },
}
