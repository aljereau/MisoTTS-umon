/**
 * useMediaRecorder — in-browser microphone capture for the Add-Voice flow.
 *
 * Wraps the MediaRecorder + getUserMedia lifecycle behind a small state machine so
 * the dialog UI never touches the raw browser APIs. The recorded audio is returned as
 * a Blob (Chrome: audio/webm;codecs=opus) which the caller wraps in a File and POSTs
 * to /api/voices — the server's ffmpeg step content-sniffs and transcodes it to the
 * 24 kHz mono WAV the model needs, so no specific format is required here.
 *
 * Secure-context note: getUserMedia only works over HTTPS or on localhost. The
 * playground is served from http://localhost:7860, which browsers treat as secure.
 *
 * Lifecycle guarantees:
 *  - The mic stream's tracks are always stopped (mic indicator off) on stop/reset/unmount.
 *  - Object URLs for preview playback are revoked when replaced or on unmount (no leaks).
 *  - A hard safety cap auto-stops a runaway recording so a forgotten tab can't record
 *    forever.
 */
import { useState, useRef, useCallback, useEffect } from 'react'

export type RecorderState = 'idle' | 'recording' | 'recorded'

/** Hard cap so a forgotten recording can't run unbounded. */
const MAX_RECORDING_SECONDS = 120

export interface UseMediaRecorder {
  state: RecorderState
  /** Elapsed seconds while recording (frozen at final length once recorded). */
  seconds: number
  error: string | null
  /** The recorded audio once stopped, else null. */
  blob: Blob | null
  /** Object URL for preview playback, else null. */
  url: string | null
  start: () => Promise<void>
  stop: () => void
  reset: () => void
}

/** Pick a MIME type the browser actually supports, preferring opus-in-webm. */
function pickMimeType(): string {
  if (typeof MediaRecorder === 'undefined') return ''
  const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']
  for (const c of candidates) {
    if (MediaRecorder.isTypeSupported(c)) return c
  }
  return '' // let the browser choose its default
}

export function useMediaRecorder(): UseMediaRecorder {
  const [state, setState] = useState<RecorderState>('idle')
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [blob, setBlob] = useState<Blob | null>(null)
  const [url, setUrl] = useState<string | null>(null)

  const recorderRef = useRef<MediaRecorder | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const urlRef = useRef<string | null>(null)

  // Release the mic and stop the elapsed-time ticker. Safe to call repeatedly.
  const teardownStream = useCallback(() => {
    if (timerRef.current) { clearInterval(timerRef.current); timerRef.current = null }
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
  }, [])

  const reset = useCallback(() => {
    teardownStream()
    recorderRef.current = null
    chunksRef.current = []
    if (urlRef.current) { URL.revokeObjectURL(urlRef.current); urlRef.current = null }
    setBlob(null)
    setUrl(null)
    setSeconds(0)
    setError(null)
    setState('idle')
  }, [teardownStream])

  const stop = useCallback(() => {
    // onstop (registered in start) finalizes the blob, releases the mic, and sets state.
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop()
    }
  }, [])

  const start = useCallback(async () => {
    setError(null)
    if (typeof MediaRecorder === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
      setError('Recording is not supported in this browser')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const mimeType = pickMimeType()
      const rec = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream)
      recorderRef.current = rec
      chunksRef.current = []

      rec.ondataavailable = (e) => { if (e.data.size > 0) chunksRef.current.push(e.data) }
      rec.onstop = () => {
        teardownStream()
        const type = rec.mimeType || mimeType || 'audio/webm'
        const recorded = new Blob(chunksRef.current, { type })
        if (urlRef.current) URL.revokeObjectURL(urlRef.current)
        const objectUrl = URL.createObjectURL(recorded)
        urlRef.current = objectUrl
        setBlob(recorded)
        setUrl(objectUrl)
        setState('recorded')
      }

      // Clean slate for a fresh take (revoke any previous preview).
      if (urlRef.current) { URL.revokeObjectURL(urlRef.current); urlRef.current = null }
      setBlob(null)
      setUrl(null)
      setSeconds(0)
      rec.start()
      setState('recording')

      // Elapsed-time ticker + hard safety cap.
      timerRef.current = setInterval(() => {
        setSeconds((s) => {
          const next = s + 1
          if (next >= MAX_RECORDING_SECONDS) stop()
          return next
        })
      }, 1000)
    } catch (e: unknown) {
      teardownStream()
      // Permission denial is the common case; surface a clear, non-technical message.
      const name = e instanceof DOMException ? e.name : ''
      setError(
        name === 'NotAllowedError'
          ? 'Microphone access was blocked. Allow it in your browser to record.'
          : name === 'NotFoundError'
          ? 'No microphone found.'
          : e instanceof Error ? e.message : 'Could not start recording',
      )
      setState('idle')
    }
  }, [teardownStream, stop])

  // Stop the mic and revoke URLs if the component unmounts mid-recording.
  useEffect(() => () => {
    teardownStream()
    if (urlRef.current) URL.revokeObjectURL(urlRef.current)
  }, [teardownStream])

  return { state, seconds, error, blob, url, start, stop, reset }
}
