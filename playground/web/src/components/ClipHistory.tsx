import type { Clip } from '@/hooks/useClipHistory'
import { Button } from '@/components/ui/button'

interface ClipHistoryProps {
  clips: Clip[]
  /** Similarity threshold from /api/health, for score colouring. */
  threshold: number
  onRemove: (id: string) => void
  onClear: () => void
}

/**
 * Persistent "Your clips" history — every generated best-take and stitched narration,
 * newest first, surviving reloads (see useClipHistory). Each row plays + downloads the
 * audio. Renders nothing when empty so it never adds noise to a fresh workspace.
 */
export function ClipHistory({ clips, threshold, onRemove, onClear }: ClipHistoryProps) {
  if (clips.length === 0) return null

  return (
    <div className="mt-9">
      <div className="flex items-center justify-between mb-3">
        <h2 className="font-display text-2xl">
          Your clips <span className="text-stone-400 text-base">({clips.length})</span>
        </h2>
        <Button variant="ghost" size="sm" onClick={onClear}>
          Clear all
        </Button>
      </div>

      <div className="flex flex-col gap-2.5">
        {clips.map((c) => {
          const sim = c.similarity
          const simColor =
            sim == null ? '#a8a29e' : sim >= threshold ? '#059669' : sim >= 0.6 ? '#d97706' : '#dc2626'
          return (
            <div key={c.id} className="flex items-center gap-3 bg-white border border-stone-200 rounded-xl p-3">
              <div className="min-w-0 flex-1">
                <p className="text-sm truncate" title={c.text}>{c.text}</p>
                <p className="text-xs text-stone-400 mt-0.5">
                  {c.voiceName}{c.kind === 'narration' ? ' · narration' : ''}
                </p>
              </div>
              {sim != null && (
                <span className="text-sm font-bold tnum shrink-0" style={{ color: simColor }}>
                  {Math.round(sim * 100)}%
                </span>
              )}
              <audio controls preload="none" src={c.wav} className="w-[220px] shrink-0" />
              <a
                href={c.wav}
                download
                className="text-stone-400 hover:text-stone-700 text-base shrink-0"
                title="Download"
              >
                ⬇
              </a>
              <button
                onClick={() => onRemove(c.id)}
                className="text-stone-300 hover:text-red-500 text-sm shrink-0"
                title="Remove from history"
              >
                ✕
              </button>
            </div>
          )
        })}
      </div>
    </div>
  )
}
