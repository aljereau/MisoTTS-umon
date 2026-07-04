interface ReferencePlayerProps {
  voiceId: string
  seconds: number | null
}

/**
 * Plays the selected voice's reference sample (the original recording the clone is
 * built from), served by the backend at /api/voices/{id}/audio. Keyed by voiceId in
 * the parent so switching voices swaps the audio cleanly.
 */
export function ReferencePlayer({ voiceId, seconds }: ReferencePlayerProps) {
  return (
    <div className="flex items-center gap-2.5 mt-2">
      <span className="text-xs uppercase tracking-wide text-stone-400 font-semibold shrink-0">
        Reference{seconds != null ? ` · ${seconds}s` : ''}
      </span>
      <audio
        controls
        preload="none"
        src={`/api/voices/${voiceId}/audio`}
        className="w-[260px] shrink-0"
      />
    </div>
  )
}
