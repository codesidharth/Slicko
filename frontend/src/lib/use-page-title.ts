import { useEffect } from 'react'

export const DEFAULT_TITLE = 'SLICKO — Everything you shop, in one place'

/** Sets the browser tab title: `usePageTitle('Cart')` -> "Cart · SLICKO". */
export function usePageTitle(title?: string) {
  useEffect(() => {
    document.title = title ? `${title} · SLICKO` : DEFAULT_TITLE
  }, [title])
}
