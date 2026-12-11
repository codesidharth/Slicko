import type { TokenPair } from '@/types/auth'
import { ApiError, networkError, normalizeApiError } from './errors'
import { tokenStore } from './token-store'

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1').replace(/\/$/, '')

export const SESSION_EXPIRED_EVENT = 'slicko:session-expired'

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  auth?: boolean
  signal?: AbortSignal
}

async function send(path: string, { method = 'GET', body, auth, signal }: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  // FormData (avatar upload): let the browser set `multipart/form-data; boundary=...` itself.
  const isForm = typeof FormData !== 'undefined' && body instanceof FormData
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  const access = tokenStore.getAccess()
  if (auth && access) headers.Authorization = `Bearer ${access}`

  try {
    return await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw networkError()
  }
}

async function parse<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T
  const text = await response.text()
  let data: unknown = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = null
    }
  }
  if (!response.ok) throw normalizeApiError(response.status, data, response.headers.get('Retry-After'))
  return data as T
}

let refreshInFlight: Promise<boolean> | null = null

/** One shared refresh for concurrent 401s, so a rotated token is never reused. */
export function refreshSession(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight
  const refresh = tokenStore.getRefresh()
  if (!refresh) return Promise.resolve(false)

  refreshInFlight = (async () => {
    try {
      const response = await send('/auth/token/refresh/', { method: 'POST', body: { refresh } })
      const tokens = await parse<TokenPair>(response)
      tokenStore.save(tokens)
      return true
    } catch (error) {
      if (error instanceof ApiError && error.status === 0) throw error
      tokenStore.clear()
      return false
    } finally {
      refreshInFlight = null
    }
  })()
  return refreshInFlight
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let response = await send(path, options)

  if (response.status === 401 && options.auth) {
    const refreshed = await refreshSession()
    if (!refreshed) {
      if (typeof window !== 'undefined') window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
      throw normalizeApiError(401, { detail: 'Your session has expired. Please sign in again.' })
    }
    response = await send(path, options)
  }

  return parse<T>(response)
}
