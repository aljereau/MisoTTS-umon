import type { Voice } from '@/hooks/useVoices'

interface VoiceListProps {
  voices: Voice[]
  currentId: string | null
  onSelect: (id: string) => void
  onDelete: (id: string) => void
}

/**
 * Sidebar voice list. Each row: square avatar with first initial,
 * name + duration, delete button (visible on hover).
 */
export function VoiceList({ voices, currentId, onSelect, onDelete }: VoiceListProps) {
  if (voices.length === 0) {
    return (
      <div className="text-sm text-stone-400 px-3 py-3">
        No voices yet — add one below.
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-px">
      {voices.map((v) => (
        <div
          key={v.id}
          className={`flex items-center gap-3 px-3 py-2.5 rounded-xl cursor-pointer group transition-colors ${
            currentId === v.id
              ? 'bg-stone-100 ring-1 ring-stone-200'
              : 'hover:bg-stone-50'
          }`}
          onClick={() => onSelect(v.id)}
        >
          {/* First-letter avatar */}
          <div className="w-9 h-9 rounded-lg bg-stone-900 text-white grid place-items-center font-bold text-sm shrink-0">
            {(v.name || '?').slice(0, 1).toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <div className="font-semibold text-sm truncate">{v.name}</div>
            <div className="text-xs text-stone-400 tnum">{v.seconds ?? '?'}s</div>
          </div>
          {/* Delete — only visible on row hover */}
          <button
            className="opacity-0 group-hover:opacity-60 hover:!opacity-100 text-stone-400 hover:text-red-500 text-sm transition-opacity"
            onClick={(e) => {
              e.stopPropagation()
              onDelete(v.id)
            }}
            title="Delete voice"
          >
            ✕
          </button>
        </div>
      ))}
    </div>
  )
}
