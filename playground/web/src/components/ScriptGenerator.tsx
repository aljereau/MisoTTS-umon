import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

interface ScriptGeneratorProps {
  disabled?: boolean
  /** Called with the generated script text; the parent puts it in the say-this box. */
  onGenerated: (script: string) => void
}

/**
 * "Write with AI" affordance for the generation form.
 *
 * Collapsed to a single link until clicked, so it never competes with the main
 * say-this textarea. When opened, takes a one-line brief and POSTs it to /api/script
 * (Gemini, server-side) — on success it hands the script back via onGenerated and
 * collapses. Kept separate from GenerateCard so the form card stays focused and this
 * networked behavior is self-contained.
 */
export function ScriptGenerator({ disabled, onGenerated }: ScriptGeneratorProps) {
  const [open, setOpen] = useState(false)
  const [brief, setBrief] = useState('')
  const [writing, setWriting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleWrite() {
    const prompt = brief.trim()
    if (!prompt) { setError('Describe what it should say'); return }
    setWriting(true)
    setError(null)
    try {
      const res = await fetch('/api/script', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `HTTP ${res.status}`)
      }
      const { script } = await res.json()
      onGenerated(script)
      setOpen(false)
      setBrief('')
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not write a script')
    } finally {
      setWriting(false)
    }
  }

  if (!open) {
    return (
      <button
        type="button"
        className="text-[13px] font-semibold text-stone-500 hover:text-stone-800 transition-colors mb-2.5"
        onClick={() => setOpen(true)}
        disabled={disabled}
      >
        ✨ Write with AI
      </button>
    )
  }

  return (
    <div className="mb-3 rounded-xl border border-stone-200 bg-stone-50 p-3">
      <div className="flex gap-2">
        <Input
          autoFocus
          value={brief}
          onChange={(e) => setBrief(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !writing) handleWrite() }}
          placeholder="e.g. a warm 15-second ad for a coffee subscription"
          disabled={writing}
        />
        <Button onClick={handleWrite} disabled={writing}>
          {writing ? 'Writing…' : 'Write'}
        </Button>
        <Button variant="ghost" onClick={() => { setOpen(false); setError(null) }} disabled={writing}>
          Cancel
        </Button>
      </div>
      {error && <p className="text-sm text-red-600 mt-2">{error}</p>}
    </div>
  )
}
