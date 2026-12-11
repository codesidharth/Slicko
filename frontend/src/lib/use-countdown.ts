import { useCallback, useEffect, useRef, useState } from 'react'

/** Whole seconds left until a deadline. `start(30)` begins; `remaining` hits 0 and stays there. */
export function useCountdown() {
  const [remaining, setRemaining] = useState(0)
  const endsAt = useRef(0)
  const running = remaining > 0

  const start = useCallback((seconds: number) => {
    endsAt.current = Date.now() + seconds * 1000
    setRemaining(Math.max(0, Math.ceil(seconds)))
  }, [])

  useEffect(() => {
    if (!running) return
    const id = window.setInterval(() => {
      setRemaining(Math.max(0, Math.ceil((endsAt.current - Date.now()) / 1000)))
    }, 250)
    return () => window.clearInterval(id)
  }, [running])

  return { remaining, start }
}

/** 75 -> "1:15" */
export function formatClock(seconds: number): string {
  const safe = Math.max(0, seconds)
  return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, '0')}`
}
