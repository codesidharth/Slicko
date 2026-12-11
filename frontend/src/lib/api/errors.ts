export type FieldErrors = Record<string, string[]>

export class ApiError extends Error {
  readonly status: number
  readonly fieldErrors: FieldErrors
  readonly detail: string | null
  /** Seconds to wait before retrying, from a 429 (`retry_after` in the body or the Retry-After header). */
  readonly retryAfter: number | null

  constructor(
    status: number,
    message: string,
    fieldErrors: FieldErrors = {},
    detail: string | null = null,
    retryAfter: number | null = null,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.fieldErrors = fieldErrors
    this.detail = detail
    this.retryAfter = retryAfter
  }

  field(name: string): string | undefined {
    return this.fieldErrors[name]?.[0]
  }

  get isNetwork() {
    return this.status === 0
  }
  get isUnauthorized() {
    return this.status === 401
  }
  get isForbidden() {
    return this.status === 403
  }
  get isNotFound() {
    return this.status === 404
  }
  get isThrottled() {
    return this.status === 429
  }
}

export const NETWORK_ERROR_MESSAGE =
  "We couldn't reach SLICKO right now. Check your connection and try again."
export const THROTTLE_MESSAGE = 'Too many attempts. Please wait and try again.'
export const SERVER_ERROR_MESSAGE = 'Something went wrong on our side. Please try again in a moment.'
export const FORBIDDEN_MESSAGE = "You don't have access to this."
export const NOT_FOUND_MESSAGE = "We couldn't find that. It may have been removed."

function toMessages(value: unknown): string[] {
  if (typeof value === 'string') return [value]
  if (Array.isArray(value)) return value.filter((item): item is string => typeof item === 'string')
  return []
}

/** "45 seconds", "3 minutes", "2 hours" */
export function formatWait(seconds: number): string {
  if (seconds < 90) return `${Math.max(1, Math.round(seconds))} seconds`
  if (seconds < 5400) return `${Math.round(seconds / 60)} minutes`
  return `${Math.round(seconds / 3600)} hours`
}

function parseRetryAfter(body: unknown, headerValue: string | null | undefined): number | null {
  const fromBody =
    body && typeof body === 'object' && 'retry_after' in body ? Number((body as { retry_after: unknown }).retry_after) : NaN
  if (Number.isFinite(fromBody) && fromBody > 0) return Math.ceil(fromBody)
  const fromHeader = Number(headerValue)
  if (Number.isFinite(fromHeader) && fromHeader > 0) return Math.ceil(fromHeader)
  return null
}

/** Supports both DRF shapes: `{ field: [msg] }` and `{ detail: msg }`. */
export function normalizeApiError(status: number, body: unknown, retryAfterHeader?: string | null): ApiError {
  if (status === 429) {
    const retryAfter = parseRetryAfter(body, retryAfterHeader)
    const message = retryAfter ? `Too many attempts. Please try again in ${formatWait(retryAfter)}.` : THROTTLE_MESSAGE
    return new ApiError(status, message, {}, message, retryAfter)
  }
  if (status >= 500) return new ApiError(status, SERVER_ERROR_MESSAGE, {}, SERVER_ERROR_MESSAGE)

  const fieldErrors: FieldErrors = {}
  let detail: string | null = null

  if (body && typeof body === 'object' && !Array.isArray(body)) {
    for (const [key, value] of Object.entries(body as Record<string, unknown>)) {
      if (key === 'detail' || key === 'non_field_errors') {
        detail = toMessages(value)[0] ?? detail
        continue
      }
      const messages = toMessages(value)
      if (messages.length) fieldErrors[key] = messages
    }
  }

  if (status === 403) {
    // Never show the server's technical wording for "role not allowed".
    return new ApiError(status, FORBIDDEN_MESSAGE, {}, FORBIDDEN_MESSAGE)
  }
  if (status === 404 && !detail) detail = NOT_FOUND_MESSAGE

  const message = detail ?? Object.values(fieldErrors)[0]?.[0] ?? 'Request failed. Please try again.'
  return new ApiError(status, message, fieldErrors, detail)
}

export function networkError(): ApiError {
  return new ApiError(0, NETWORK_ERROR_MESSAGE, {}, NETWORK_ERROR_MESSAGE)
}
