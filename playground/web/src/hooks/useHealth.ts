import { useState, useEffect, useRef } from 'react'

/** Shape returned by /api/health */
export interface HealthState {
  ready: boolean
  error: string | null
  threshold: number
  sr: number | null
}

/**
 * Polls /api/health every 3 seconds until ready, then stops.
 * Returns the latest health state.
 */
export function useHealth(): HealthState {
  const [state, setState] = useState<HealthState>({
    ready: false,
    error: null,
    // Default similarity threshold — /api/health overrides this once loaded.
    threshold: 0.86,
    sr: null,
  })
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    let active = true

    async function poll() {
      try {
        const res = await fetch('/api/health')
        const h: HealthState = await res.json()
        if (!active) return
        setState(h)
        if (!h.ready && !h.error) {
          // Keep polling while warming up
          timerRef.current = setTimeout(poll, 3000)
        }
      } catch {
        if (!active) return
        timerRef.current = setTimeout(poll, 3000)
      }
    }

    poll()
    return () => {
      active = false
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  }, [])

  return state
}
