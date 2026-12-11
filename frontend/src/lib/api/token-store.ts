import type { TokenPair } from '@/types/auth'

/**
 * Single place that owns token storage, so the team can swap to an
 * HttpOnly refresh cookie later without touching pages.
 *
 * - Access token lives in memory only (15 min lifetime).
 * - Refresh token lives in sessionStorage by default (cleared when the tab
 *   closes). "Keep me signed in" moves it to localStorage so it survives a
 *   browser restart. It does NOT extend the backend's 7-day refresh lifetime.
 * - Web storage is readable by any script on the origin (XSS risk); this is
 *   the approved interim approach for the JSON-token contract.
 */
const REFRESH_KEY = 'slicko.refresh'

let accessToken: string | null = null

function stores(): Storage[] {
  if (typeof window === 'undefined') return []
  return [window.sessionStorage, window.localStorage]
}

export const tokenStore = {
  getAccess(): string | null {
    return accessToken
  },

  getRefresh(): string | null {
    for (const store of stores()) {
      const value = store.getItem(REFRESH_KEY)
      if (value) return value
    }
    return null
  },

  /** Saves both tokens together — refresh rotation revokes the old one. */
  save(tokens: TokenPair, persist?: boolean) {
    accessToken = tokens.access
    if (typeof window === 'undefined') return
    const keepPersistent = persist ?? window.localStorage.getItem(REFRESH_KEY) !== null
    window.sessionStorage.removeItem(REFRESH_KEY)
    window.localStorage.removeItem(REFRESH_KEY)
    const target = keepPersistent ? window.localStorage : window.sessionStorage
    target.setItem(REFRESH_KEY, tokens.refresh)
  },

  clear() {
    accessToken = null
    for (const store of stores()) store.removeItem(REFRESH_KEY)
  },
}
