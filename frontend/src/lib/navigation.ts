/** Only same-origin relative paths are allowed as a post-login destination. */
export function safeNextPath(next: string | null | undefined, fallback = '/'): string {
  if (!next) return fallback
  if (!next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) return fallback
  if (next.startsWith('/login') || next.startsWith('/register')) return fallback
  return next
}

export function loginHref(next?: string) {
  return next ? `/login?next=${encodeURIComponent(next)}` : '/login'
}

export function describeDevice(): string {
  if (typeof navigator === 'undefined') return ''
  const ua = navigator.userAgent
  const browser = /Edg\//.test(ua)
    ? 'Edge'
    : /Chrome\//.test(ua)
      ? 'Chrome'
      : /Firefox\//.test(ua)
        ? 'Firefox'
        : /Safari\//.test(ua)
          ? 'Safari'
          : 'Browser'
  const os = /Windows/.test(ua)
    ? 'Windows'
    : /Android/.test(ua)
      ? 'Android'
      : /iPhone|iPad/.test(ua)
        ? 'iOS'
        : /Mac OS X/.test(ua)
          ? 'macOS'
          : /Linux/.test(ua)
            ? 'Linux'
            : 'device'
  return `${browser} on ${os}`.slice(0, 150)
}

interface NameSource {
  first_name: string
  last_name: string
  email: string | null
  phone?: string | null
}

export function displayName(user: NameSource) {
  const full = `${user.first_name} ${user.last_name}`.trim()
  return full || user.email?.split('@')[0] || user.phone || 'SLICKO member'
}

export function initials(user: NameSource) {
  const value = `${user.first_name.charAt(0)}${user.last_name.charAt(0)}`.trim()
  return (value || user.email?.charAt(0) || 'S').toUpperCase()
}
