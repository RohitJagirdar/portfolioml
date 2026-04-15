import * as Tooltip from '@radix-ui/react-tooltip'
import { AlertTriangle } from 'lucide-react'
import type { Listing } from '@/types/api'
import { REGION_FLAGS, CONFIDENCE_COLORS, cn } from '@/theme/tokens'

interface Props {
  listing: Listing
  compact?: boolean
}

export function ListingBadge({ listing, compact = false }: Props) {
  const flag = listing.country_code ? (REGION_FLAGS[listing.country_code] ?? '🌐') : '🌐'
  const confidenceDot = CONFIDENCE_COLORS[listing.detection_confidence] ?? 'bg-slate-400'

  const badge = (
    <span className={cn(
      'inline-flex items-center gap-1 font-mono text-xs text-[var(--color-muted)]',
      'bg-slate-100 dark:bg-slate-800 rounded px-1.5 py-0.5 border border-[var(--color-border)]'
    )}>
      <span aria-hidden="true">{flag}</span>
      <span>{listing.exchange_display_name}</span>
      {!compact && (
        <>
          <span className="text-[var(--color-border)]">·</span>
          <span>{listing.trading_currency}</span>
        </>
      )}
      <span
        className={cn('w-1.5 h-1.5 rounded-full shrink-0', confidenceDot)}
        aria-label={`Detection confidence: ${listing.detection_confidence}`}
        title={`Detection: ${listing.detection_confidence}`}
      />
      {listing.detection_confidence === 'low' && (
        <AlertTriangle size={10} className="text-amber-500 shrink-0" aria-hidden="true" />
      )}
    </span>
  )

  const tooltipContent = (
    <div className="text-xs space-y-0.5">
      {listing.mic && <div><span className="text-[var(--color-muted)]">MIC:</span> {listing.mic}</div>}
      <div><span className="text-[var(--color-muted)]">Timezone:</span> {listing.timezone}</div>
      <div><span className="text-[var(--color-muted)]">Currency:</span> {listing.trading_currency}</div>
      <div><span className="text-[var(--color-muted)]">Region:</span> {listing.region_bucket}</div>
      <div>
        <span className="text-[var(--color-muted)]">Confidence:</span>{' '}
        <span className={cn(
          listing.detection_confidence === 'high' ? 'text-green-600 dark:text-green-400' :
          listing.detection_confidence === 'medium' ? 'text-amber-600 dark:text-amber-400' :
          'text-red-600 dark:text-red-400'
        )}>
          {listing.detection_confidence}
        </span>
      </div>
      {listing.detection_notes && (
        <div className="italic text-[var(--color-muted)]">{listing.detection_notes}</div>
      )}
    </div>
  )

  return (
    <Tooltip.Provider delayDuration={300}>
      <Tooltip.Root>
        <Tooltip.Trigger asChild>
          <button type="button" className="cursor-default focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[var(--color-primary)] rounded">
            {badge}
          </button>
        </Tooltip.Trigger>
        <Tooltip.Portal>
          <Tooltip.Content
            side="top"
            className="z-50 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] shadow-lg px-3 py-2 text-slate-700 dark:text-slate-200 max-w-xs"
            sideOffset={4}
          >
            {tooltipContent}
            <Tooltip.Arrow className="fill-[var(--color-border)]" />
          </Tooltip.Content>
        </Tooltip.Portal>
      </Tooltip.Root>
    </Tooltip.Provider>
  )
}
