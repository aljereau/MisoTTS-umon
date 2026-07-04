import type { Job } from '@/types'
import { TakeCard } from './TakeCard'

interface ResultsSectionProps {
  job: Job | null
  nTakes: number
  threshold: number
}

/**
 * Results grid + progress bar.
 *
 * INCREMENTAL AUDIO INVARIANT:
 * - Takes are keyed by take.i (stable — never changes after the take is created).
 * - Visual ordering by similarity is done via CSS `order` on the flex item wrapper,
 *   NOT by reordering the array (which would reuse DOM elements by position).
 * - TakeCard is memoized so poll updates to unrelated takes do not re-render a
 *   playing card's audio element.
 */
export function ResultsSection({ job, nTakes, threshold }: ResultsSectionProps) {
  const doneTakes = job?.takes.length ?? 0

  // Build order map: sort by similarity desc for takes that have similarity,
  // append unsimulated takes at the end. Pure derived data, never mutates source.
  const orderMap = new Map<number, number>()
  if (job) {
    const withSim = job.takes.filter((t) => t.similarity != null)
    const withoutSim = job.takes.filter((t) => t.similarity == null)
    ;[...withSim].sort((a, b) => (b.similarity ?? 0) - (a.similarity ?? 0))
      .forEach((t, rank) => orderMap.set(t.i, rank))
    withoutSim.forEach((t) => orderMap.set(t.i, 90))
  }

  const progressWidth = nTakes > 0 ? Math.round((doneTakes / nTakes) * 100) : 0
  const progressLabel = !job
    ? ''
    : job.status === 'done'
    ? `${doneTakes} version${doneTakes !== 1 ? 's' : ''} · done`
    : `${doneTakes}/${nTakes} · creating…`

  return (
    <div>
      <div className="flex items-center gap-4 mb-4">
        <h2 className="font-display text-2xl">Results</h2>
        <div className="flex-1 max-w-[300px] h-1.5 rounded-full bg-stone-200 overflow-hidden">
          <div
            className="block h-full bg-stone-900 transition-all duration-500 ease-out"
            style={{ width: `${progressWidth}%` }}
          />
        </div>
        <span className="text-[13px] text-stone-400">{progressLabel}</span>
      </div>

      {!job || job.takes.length === 0 ? (
        <div className="text-center text-stone-400 py-14 border border-dashed border-stone-200 rounded-2xl text-sm">
          Your voice clips will appear here — best match first.
        </div>
      ) : (
        <div className="flex flex-wrap gap-4">
          {job.takes.map((take) => (
            <div
              key={take.i}
              style={{ order: orderMap.get(take.i) ?? 90 }}
            >
              <TakeCard
                take={take}
                isBest={job.best === take.i}
                threshold={threshold}
              />
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
