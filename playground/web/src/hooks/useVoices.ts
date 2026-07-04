import { useState, useCallback } from 'react'

/** Shape returned by /api/voices */
export interface Voice {
  id: string
  name: string
  transcript: string
  seconds: number
}

/**
 * Manages the voice list state and provides helpers to load/add/delete voices.
 */
export function useVoices() {
  const [voices, setVoices] = useState<Voice[]>([])
  const [loading, setLoading] = useState(false)

  const loadVoices = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch('/api/voices')
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data: Voice[] = await res.json()
      setVoices(data)
      return data
    } catch (e) {
      console.error('loadVoices failed', e)
      return []
    } finally {
      setLoading(false)
    }
  }, [])

  const deleteVoice = useCallback(async (id: string) => {
    const res = await fetch(`/api/voices/${id}`, { method: 'DELETE' })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
  }, [])

  return { voices, loading, loadVoices, deleteVoice }
}
