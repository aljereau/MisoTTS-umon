import { cn } from '@/lib/utils'
import type { HealthState } from '@/hooks/useHealth'

interface StatusPillProps {
  health: HealthState
}

/**
 * Status pill displayed top-right of the main area.
 * Shows a colored dot + text reflecting /api/health state:
 *   - amber "warming up…" while ready=false and error=null
 *   - emerald "ready" when ready=true
 *   - red "load error" when error is set
 */
export function StatusPill({ health }: StatusPillProps) {
  const label = health.error
    ? 'load error'
    : health.ready
    ? 'ready'
    : 'warming up…'

  const dotClass = health.error
    ? 'bg-red-500'
    : health.ready
    ? 'bg-emerald-500'
    : 'bg-amber-500'

  return (
    <span className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white border border-stone-200 text-xs text-stone-500 shadow-sm">
      <span className={cn('w-1.5 h-1.5 rounded-full', dotClass)} />
      {label}
    </span>
  )
}
