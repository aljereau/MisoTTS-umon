import { useState, useEffect, useCallback } from 'react'

/**
 * A persisted, generated clip. Metadata lives in localStorage; the audio is a server
 * file under GEN_DIR served at `wav`. The server prunes GEN_DIR by age (see
 * RETENTION_HOURS in playground/server.py), so a clip whose audio has aged out will
 * 404 on play — the entry stays until the user removes it.
 */
export interface Clip {
  /** Stable unique id — the take/narration wav filename (unique per generation). */
  id: string
  voiceId: string
  voiceName: string
  text: string
  /** "/api/audio/..." URL of the audio. */
  wav: string
  similarity: number | null
  kind: 'take' | 'narration'
  createdAt: number
}

const KEY = 'miso.clips.v1'
const MAX_CLIPS = 50 // cap the history so localStorage can't grow without bound

function loadClips(): Clip[] {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as Clip[]) : []
  } catch {
    return []
  }
}

/**
 * Persistent generation history backed by localStorage. Survives reloads and
 * voice/mode switches. addClip is idempotent on `id` so poll-driven "done"
 * transitions can't double-add the same take.
 */
export function useClipHistory() {
  const [clips, setClips] = useState<Clip[]>(loadClips)

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(clips))
    } catch {
      /* quota exceeded or storage disabled — history is best-effort, not critical */
    }
  }, [clips])

  const addClip = useCallback((clip: Clip) => {
    setClips((cs) => (cs.some((c) => c.id === clip.id) ? cs : [clip, ...cs].slice(0, MAX_CLIPS)))
  }, [])

  const removeClip = useCallback((id: string) => {
    setClips((cs) => cs.filter((c) => c.id !== id))
  }, [])

  const clearClips = useCallback(() => setClips([]), [])

  return { clips, addClip, removeClip, clearClips }
}
