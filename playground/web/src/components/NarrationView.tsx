import { useState } from 'react'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Slider } from '@/components/ui/slider'
import { Label } from '@/components/ui/label'
import { ScriptGenerator } from './ScriptGenerator'
import { splitScript } from '@/lib/splitScript'
import { runGeneration, takeFilename } from '@/lib/generate'
import { styleToTemp, styleLabel } from '@/lib/delivery'
import type { Job, Take } from '@/types'
import type { Clip } from '@/hooks/useClipHistory'

interface NarrationViewProps {
  voiceId: string | null
  voiceName: string | null
  isReady: boolean
  /** Similarity threshold from /api/health (for per-line score colouring). */
  threshold: number
  /** Called with the stitched narration so it lands in the persistent clip history. */
  onClip: (clip: Clip) => void
}

type LineStatus = 'idle' | 'generating' | 'done' | 'error'

interface NarrationLine {
  id: number
  text: string
  job: Job | null
  /** The best take chosen for this line (job.best), used for playback + stitch. */
  best: Take | null
  status: LineStatus
}

/**
 * NarrationView — the multi-line "Script" workspace.
 *
 * Flow: write/generate a script → split into one-sentence lines → best-of-N per line
 * (each line is an independent /api/generate job, so a single line can be re-rolled)
 * → stitch the chosen best takes into one narration WAV via /api/stitch and download.
 *
 * Generation is sequential by design — the server runs one job at a time — so lines
 * are awaited in order. Self-contained state; does not touch the single-line flow.
 */
export function NarrationView({ voiceId, voiceName, isReady, threshold, onClip }: NarrationViewProps) {
  const [script, setScript] = useState('')
  const [lines, setLines] = useState<NarrationLine[]>([])
  const [nTakes, setNTakes] = useState(3)
  const [style, setStyle] = useState(45) // Delivery style 0–100 → temperature (see lib/delivery)
  const [topk, setTopk] = useState(40) // Variety
  const [running, setRunning] = useState(false)
  const [stitching, setStitching] = useState(false)
  const [stitchedUrl, setStitchedUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const busy = running || lines.some((l) => l.status === 'generating')
  const canGenerate = isReady && !!voiceId && !busy
  const allDone = lines.length > 0 && lines.every((l) => l.status === 'done' && l.best)

  function handleSplit() {
    setStitchedUrl(null)
    setError(null)
    setLines(splitScript(script).map((text, id) => ({ id, text, job: null, best: null, status: 'idle' as LineStatus })))
  }

  function patchLine(id: number, patch: Partial<NarrationLine>) {
    setLines((ls) => ls.map((l) => (l.id === id ? { ...l, ...patch } : l)))
  }

  async function generateLine(line: NarrationLine) {
    if (!voiceId) return
    setStitchedUrl(null) // any (re)generation invalidates a previous stitch
    patchLine(line.id, { status: 'generating', job: { status: 'queued', takes: [], best: null }, best: null })
    try {
      const job = await runGeneration(
        { voice_id: voiceId, text: line.text, temperature: styleToTemp(style), topk, n_takes: nTakes, seed: null },
        (j) => patchLine(line.id, { job: j }),
      )
      const best = job.best != null ? job.takes.find((t) => t.i === job.best) ?? null : null
      patchLine(line.id, { job, best, status: job.status === 'error' ? 'error' : 'done' })
    } catch (e) {
      console.error('line generation failed', e)
      patchLine(line.id, { status: 'error' })
    }
  }

  async function handleGenerateAll() {
    if (!canGenerate) return
    setRunning(true)
    setError(null)
    setStitchedUrl(null)
    try {
      // Re-read the latest line text each iteration via the rendered `lines` closure;
      // sequential await matches the single-worker server queue.
      for (const line of lines) {
        if (line.status === 'done') continue
        await generateLine(line)
      }
    } finally {
      setRunning(false)
    }
  }

  async function handleStitch() {
    const ordered = lines.filter((l) => l.best?.wav)
    if (ordered.length === 0) { setError('Generate the lines first'); return }
    setStitching(true)
    setError(null)
    try {
      const takes = ordered.map((l) => takeFilename(l.best!.wav))
      const res = await fetch('/api/stitch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ takes }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `HTTP ${res.status}`)
      }
      const { wav } = await res.json()
      setStitchedUrl(wav)
      // Persist the finished narration to the clip history.
      onClip({
        id: takeFilename(wav),
        voiceId: voiceId ?? '',
        voiceName: voiceName ?? voiceId ?? 'voice',
        text: ordered.map((l) => l.text).join(' '),
        wav,
        similarity: null,
        kind: 'narration',
        createdAt: Date.now(),
      })
    } catch (e) {
      console.error('stitch failed', e)
      setError(e instanceof Error ? e.message : 'Stitch failed')
    } finally {
      setStitching(false)
    }
  }

  return (
    <>
      <Card>
        <CardContent className="p-6">
          <ScriptGenerator onGenerated={setScript} disabled={!isReady} />
          <Textarea
            value={script}
            onChange={(e) => setScript(e.target.value)}
            rows={5}
            placeholder="Paste or write a full script. We'll split it into lines and voice each one…"
          />
          <div className="grid grid-cols-2 gap-7 mt-5">
            <div>
              <div className="flex justify-between items-baseline mb-2.5">
                <Label>Delivery style</Label>
                <span className="text-[13px] font-bold">{styleLabel(style)}</span>
              </div>
              <Slider min={0} max={100} step={1} value={[style]} onValueChange={([v]) => setStyle(v)} />
            </div>
            <div>
              <div className="flex justify-between items-baseline mb-2.5">
                <Label>Variety</Label>
                <span className="text-[13px] font-bold tnum">{topk}</span>
              </div>
              <Slider min={10} max={100} step={5} value={[topk]} onValueChange={([v]) => setTopk(v)} />
            </div>
          </div>

          <div className="flex items-center justify-between gap-5 mt-5">
            <div className="flex items-center gap-3">
              <Label>Takes per line</Label>
              <div className="w-[140px]">
                <Slider min={1} max={6} step={1} value={[nTakes]} onValueChange={([v]) => setNTakes(v)} />
              </div>
              <span className="text-[13px] font-bold tnum">{nTakes}</span>
            </div>
            <Button variant="outline" onClick={handleSplit} disabled={!script.trim() || busy}>
              Split into lines
            </Button>
          </div>
        </CardContent>
      </Card>

      {lines.length > 0 && (
        <div className="mt-6">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-display text-2xl">
              Lines <span className="text-stone-400 text-base">({lines.length})</span>
            </h2>
            <Button onClick={handleGenerateAll} disabled={!canGenerate}>
              {running ? 'Voicing…' : 'Generate all'}
            </Button>
          </div>

          <div className="flex flex-col gap-2.5">
            {lines.map((line, idx) => (
              <LineRow
                key={line.id}
                index={idx}
                line={line}
                threshold={threshold}
                onReroll={() => generateLine(line)}
                disabled={busy || !isReady || !voiceId}
              />
            ))}
          </div>

          <div className="mt-6 flex items-center gap-4 flex-wrap">
            <Button onClick={handleStitch} disabled={!allDone || stitching}>
              {stitching ? 'Stitching…' : 'Stitch & export'}
            </Button>
            {!allDone && <span className="text-sm text-stone-400">Voice every line to enable export.</span>}
            {stitchedUrl && (
              <a href={stitchedUrl} download="narration.wav" className="text-sm font-semibold text-stone-700 underline">
                ⬇ Download narration.wav
              </a>
            )}
          </div>
          {stitchedUrl && <audio controls src={stitchedUrl} className="mt-3 w-full" />}
          {error && <p className="text-sm text-red-600 mt-3">{error}</p>}
        </div>
      )}
    </>
  )
}

interface LineRowProps {
  index: number
  line: NarrationLine
  threshold: number
  onReroll: () => void
  disabled: boolean
}

/**
 * One narration line. Audio safety mirrors TakeCard: the row is keyed by line.id and
 * the <audio src> only changes on a completed re-roll, so a playing line is not
 * remounted when a sibling line generates (patchLine leaves other lines' identity intact).
 */
function LineRow({ index, line, threshold, onReroll, disabled }: LineRowProps) {
  const sim = line.best?.similarity ?? null
  const simColor =
    sim == null ? '#a8a29e' : sim >= threshold ? '#059669' : sim >= 0.6 ? '#d97706' : '#dc2626'
  const takesSoFar = line.job?.takes.length ?? 0

  return (
    <div className="flex items-center gap-3 bg-white border border-stone-200 rounded-xl p-3">
      <span className="w-6 text-center text-xs text-stone-400 tnum shrink-0">{index + 1}</span>
      <div className="min-w-0 flex-1">
        <p className="text-sm truncate" title={line.text}>{line.text}</p>
        {line.status === 'generating' && (
          <p className="text-xs text-stone-400 mt-0.5">creating… {takesSoFar} take{takesSoFar !== 1 ? 's' : ''}</p>
        )}
        {line.status === 'error' && <p className="text-xs text-red-600 mt-0.5">failed — try again</p>}
      </div>
      {line.best?.wav && (
        <>
          <span className="text-sm font-bold tnum shrink-0" style={{ color: simColor }}>
            {sim != null ? `${Math.round(sim * 100)}%` : ''}
          </span>
          <audio controls preload="none" src={line.best.wav} className="w-[220px] shrink-0" />
        </>
      )}
      <Button variant="ghost" size="sm" onClick={onReroll} disabled={disabled} className="shrink-0">
        {line.status === 'done' ? '↻ Re-roll' : line.status === 'generating' ? '…' : 'Generate'}
      </Button>
    </div>
  )
}
