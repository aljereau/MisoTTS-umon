import { useState, useRef } from 'react'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { useMediaRecorder } from '@/hooks/useMediaRecorder'
import { cn } from '@/lib/utils'

interface AddVoiceDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** Called with new voice id after a successful upload */
  onSuccess: (voiceId: string) => void
}

type SourceMode = 'upload' | 'record'

/** Wrap a recorded Blob as a File so it rides the same multipart POST as an upload.
 *  Extension is cosmetic — the server's ffmpeg step content-sniffs the container. */
function blobToFile(blob: Blob): File {
  const subtype = (blob.type.split('/')[1] || 'webm').split(';')[0]
  return new File([blob], `recording.${subtype}`, { type: blob.type })
}

/** mm:ss elapsed-time label for the recorder. */
function fmtDuration(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60)
  const s = totalSeconds % 60
  return `${m}:${s.toString().padStart(2, '0')}`
}

/**
 * Modal for adding a new voice sample.
 *
 * Two sources, selectable via a segmented toggle:
 *  - Upload: pick an audio file (name auto-fills from the filename).
 *  - Record: capture from the microphone in-browser (MediaRecorder, see
 *    useMediaRecorder) and preview before saving.
 *
 * Either way the audio is POSTed as multipart to /api/voices (no backend change —
 * the server transcodes whatever container it receives), and "Transcribing…" shows
 * while the server writes the reference + transcript.
 */
export function AddVoiceDialog({ open, onOpenChange, onSuccess }: AddVoiceDialogProps) {
  const [mode, setMode] = useState<SourceMode>('upload')
  const [file, setFile] = useState<File | null>(null)
  const [name, setName] = useState('')
  const [transcript, setTranscript] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const recorder = useMediaRecorder()

  function reset() {
    setMode('upload')
    setFile(null)
    setName('')
    setTranscript('')
    setSaving(false)
    setError(null)
    recorder.reset() // releases the mic if a recording was in progress
  }

  function handleOpenChange(next: boolean) {
    if (!saving) {
      reset()
      onOpenChange(next)
    }
  }

  function switchMode(next: SourceMode) {
    if (saving || next === mode) return
    setError(null)
    // Clear the inactive source so Save never reads stale audio from the other tab.
    if (next === 'record') setFile(null)
    else recorder.reset()
    setMode(next)
  }

  function handleFilePick(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (!f) return
    setFile(f)
    // Auto-fill name from filename (strip extension)
    if (!name) setName(f.name.replace(/\.[^.]+$/, ''))
  }

  async function handleSave() {
    // Resolve the audio from whichever source the active mode provides.
    const audio = mode === 'record' && recorder.blob ? blobToFile(recorder.blob) : file
    if (!audio) {
      setError(mode === 'record' ? 'Record a clip first' : 'Pick an audio file')
      return
    }
    if (!name.trim()) { setError('Name the voice'); return }
    setSaving(true)
    setError(null)
    try {
      const fd = new FormData()
      fd.append('file', audio)
      fd.append('name', name.trim())
      fd.append('transcript', transcript.trim())
      const res = await fetch('/api/voices', { method: 'POST', body: fd })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `HTTP ${res.status}`)
      }
      const v = await res.json()
      reset()
      onOpenChange(false)
      onSuccess(v.id)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Upload failed')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add a voice</DialogTitle>
          <DialogDescription>
            Give us a clean sample (about 10–25 seconds). We'll transcribe it for you.
          </DialogDescription>
        </DialogHeader>

        {/* Source toggle: Upload | Record */}
        <div className="grid grid-cols-2 gap-1 p-1 mb-4 rounded-xl bg-stone-100">
          {(['upload', 'record'] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => switchMode(m)}
              className={cn(
                'py-2 rounded-lg text-sm font-semibold transition-colors',
                mode === m ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-500 hover:text-stone-700',
              )}
            >
              {m === 'upload' ? 'Upload file' : 'Record'}
            </button>
          ))}
        </div>

        {mode === 'upload' ? (
          <div className="mb-4">
            <Label className="block mb-2">Recording</Label>
            <label
              className="block cursor-pointer text-center text-stone-500 border border-dashed border-stone-300 rounded-xl py-5 hover:border-stone-400 hover:bg-stone-50 transition"
              onClick={() => fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="audio/*"
                className="hidden"
                onChange={handleFilePick}
              />
              {file
                ? <span className="text-stone-700">✓ {file.name}</span>
                : <span>📁 Choose an audio file…</span>
              }
            </label>
          </div>
        ) : (
          <div className="mb-4">
            <Label className="block mb-2">Microphone</Label>
            <div className="border border-dashed border-stone-300 rounded-xl py-6 px-4 flex flex-col items-center gap-3">
              {recorder.state === 'recording' ? (
                <>
                  <div className="flex items-center gap-2 text-stone-700">
                    <span className="w-2.5 h-2.5 rounded-full bg-red-500 animate-pulse" />
                    <span className="tnum font-semibold">{fmtDuration(recorder.seconds)}</span>
                    <span className="text-stone-400 text-sm">recording…</span>
                  </div>
                  <Button type="button" variant="outline" onClick={recorder.stop}>
                    ⏹ Stop
                  </Button>
                </>
              ) : recorder.state === 'recorded' && recorder.url ? (
                <>
                  <audio controls preload="none" src={recorder.url} className="w-full" />
                  <Button type="button" variant="ghost" size="sm" onClick={recorder.start}>
                    ↻ Re-record
                  </Button>
                </>
              ) : (
                <>
                  <Button type="button" variant="outline" onClick={recorder.start}>
                    🎙 Start recording
                  </Button>
                  <span className="text-xs text-stone-400">Speak naturally for 10–25 seconds.</span>
                </>
              )}
              {recorder.error && <p className="text-sm text-red-600">{recorder.error}</p>}
            </div>
          </div>
        )}

        <div className="mb-4">
          <Label className="block mb-2">Voice name</Label>
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. My voice"
          />
        </div>

        <div className="mb-5">
          <Label className="block mb-2">
            What's said <span className="text-stone-400 font-normal">(optional)</span>
          </Label>
          <Textarea
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            rows={2}
            placeholder="Leave blank and we'll write it down"
          />
        </div>

        {error && <p className="text-sm text-red-600 mb-3">{error}</p>}

        <div className="flex justify-end gap-2.5">
          <Button variant="outline" onClick={() => handleOpenChange(false)} disabled={saving}>
            Cancel
          </Button>
          <Button onClick={handleSave} disabled={saving}>
            {saving ? 'Transcribing…' : 'Add voice'}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}
