import React from 'react'
import type { Take } from '@/types'
import { Badge } from '@/components/ui/badge'

interface TakeCardProps {
  take: Take
  isBest: boolean
  /** Similarity threshold from /api/health (default 0.86) */
  threshold: number
}

/**
 * A single generated take card.
 * CRITICAL AUDIO INVARIANT: this component is memoized (React.memo) so that
 * poll updates that don't change this take's data do NOT re-render it.
 * The <audio> element is rendered once and never remounted — its src never changes
 * after initial mount. Changing `isBest` (for the badge) only updates a class/prop,
 * not the audio element. See App.tsx for the keying strategy (keyed by take.i, not
 * array index) that guarantees audio elements are never recreated on reorder.
 */
const TakeCard = React.memo(function TakeCard({ take, isBest, threshold }: TakeCardProps) {
  if (take.error) {
    return (
      <div className="bg-white border border-stone-200 rounded-2xl shadow-sm p-5 basis-[300px] grow max-w-[380px]">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs text-stone-400">version {take.i + 1}</span>
        </div>
        <Badge variant="red">couldn't generate</Badge>
        <p className="text-xs text-stone-400 italic mt-2">{take.error}</p>
      </div>
    )
  }

  const sim = take.similarity ?? 0

  // Meter fill: linear map of similarity range 0.3–0.9 → 4%–100%
  // Clamped so even low-similarity takes show a visible bar (min 4%).
  const meterPct = Math.max(4, Math.min(100, Math.round(((sim - 0.3) / 0.6) * 100)))

  // Color thresholds: emerald = sounds like you, amber = close, red = poor
  const simColor =
    sim >= threshold ? '#059669' : sim >= 0.6 ? '#d97706' : '#dc2626'

  // Clamp to 0: WER can exceed 1 on a badly garbled take (more transcription errors
  // than words), which would otherwise render a nonsensical negative "words clear".
  const wordsClear = take.wer != null ? Math.max(0, Math.round((1 - take.wer) * 100)) : null
  const werVariant =
    take.wer == null
      ? null
      : take.wer <= 0.2
      ? 'emerald'
      : take.wer <= 0.45
      ? 'amber'
      : 'red'

  return (
    <div
      className={`bg-white border rounded-2xl shadow-sm p-5 basis-[300px] grow max-w-[380px] transition-shadow ${
        isBest ? 'border-stone-900 ring-1 ring-stone-900' : 'border-stone-200'
      }`}
    >
      <div className="flex items-center justify-between mb-3 min-h-[24px]">
        <span className="text-xs text-stone-400 tnum">
          version {take.i + 1} · {take.dur}s
        </span>
        {isBest && (
          <Badge variant="solid" className="text-[10px] tracking-wide rounded-full">
            BEST MATCH
          </Badge>
        )}
      </div>

      {/* Similarity score */}
      <div className="flex items-baseline justify-between mb-1.5">
        <span className="text-[27px] font-bold tnum" style={{ color: simColor }}>
          {Math.round(sim * 100)}%
        </span>
        <span className="text-[11px] uppercase tracking-wide text-stone-400 font-semibold">
          sounds like you {sim >= threshold ? '✓' : ''}
        </span>
      </div>

      {/* Meter bar — functional gradient fill (not a decorative glow) */}
      <div className="h-2 rounded-full bg-stone-100 overflow-hidden">
        <div
          className="h-full rounded-full"
          style={{ width: `${meterPct}%`, background: simColor }}
        />
      </div>

      {/*
        Audio element — NEVER remounted. Rendered once on mount with the stable
        src from take.wav. React.memo + stable key={take.i} in parent guarantees
        this element persists across poll updates.
      */}
      <audio controls preload="none" src={take.wav} className="mt-3 mb-2.5 w-full" />

      <div className="flex flex-wrap gap-1.5">
        {wordsClear != null && werVariant && (
          <Badge variant={werVariant as 'emerald' | 'amber' | 'red'}>
            {wordsClear}% words clear
          </Badge>
        )}
        {take.terminal != null && (
          <Badge variant={take.terminal > 1.5 ? 'amber' : 'emerald'}>
            {take.terminal > 1.5 ? 'unfinished tone' : 'natural ending'}
          </Badge>
        )}
      </div>

      {take.transcript && (
        <p
          className="text-xs text-stone-400 italic mt-3 truncate cursor-pointer"
          onClick={(e) => (e.currentTarget.classList.toggle('truncate'))}
        >
          &ldquo;{take.transcript}&rdquo;
        </p>
      )}
    </div>
  )
})

export { TakeCard }
