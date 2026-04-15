import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { ChevronDown, ChevronUp } from 'lucide-react'
import type { Recommendation } from '@/types/api'
import { ListingBadge } from './ListingBadge'
import { ActionBadge } from './ActionBadge'
import { ForecastChart } from './ForecastChart'
import { StoryPanel } from './StoryPanel'
import { formatCurrency, cn } from '@/theme/tokens'
import { useStore } from '@/store/useStore'

interface Props {
  recommendations: Recommendation[]
}

export function RecommendationsTable({ recommendations }: Props) {
  const [expanded, setExpanded] = useState<string | null>(null)
  const setSelectedTicker = useStore((s) => s.setSelectedTicker)

  if (recommendations.length === 0) {
    return (
      <p className="text-sm text-[var(--color-muted)] italic py-4">
        No recommendations generated. Try adjusting your parameters or enabling new names.
      </p>
    )
  }

  const toggle = (ticker: string) => {
    const next = expanded === ticker ? null : ticker
    setExpanded(next)
    setSelectedTicker(next)
  }

  return (
    <div className="rounded-xl border border-[var(--color-border)] overflow-hidden">
      {/* Header */}
      <div className="grid grid-cols-[2rem_1fr_90px_80px_110px_80px_90px_32px] gap-0 bg-slate-50 dark:bg-slate-900/50 border-b border-[var(--color-border)]">
        {['#', 'Ticker', 'Action', 'Score', 'Est. Cost', 'Weight', '1Y Median', ''].map((h, i) => (
          <div key={i} className="px-3 py-2.5 text-xs font-semibold text-[var(--color-muted)] uppercase tracking-wide whitespace-nowrap">
            {h}
          </div>
        ))}
      </div>

      {/* Rows */}
      <div className="divide-y divide-[var(--color-border)]" role="table" aria-label="Stock recommendations">
        {recommendations.map((rec, idx) => {
          const isExpanded = expanded === rec.ticker
          const forecast1y = rec.multi_horizon_forecasts['1y']

          return (
            <div key={rec.ticker} role="row">
              {/* Main row */}
              <motion.div
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.05, duration: 0.2 }}
                className={cn(
                  'grid grid-cols-[2rem_1fr_90px_80px_110px_80px_90px_32px] gap-0 items-center',
                  'hover:bg-slate-50 dark:hover:bg-slate-800/30 transition-colors cursor-pointer',
                  isExpanded && 'bg-slate-50 dark:bg-slate-800/30'
                )}
                onClick={() => toggle(rec.ticker)}
                role="button"
                tabIndex={0}
                aria-expanded={isExpanded}
                aria-label={`${rec.ticker} recommendation — ${rec.action}. Press Enter to expand details.`}
                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(rec.ticker) } }}
              >
                {/* Rank */}
                <div className="px-3 py-3 text-xs text-[var(--color-muted)] font-mono">{idx + 1}</div>

                {/* Ticker + listing */}
                <div className="px-3 py-3">
                  <div className="font-mono font-bold text-slate-900 dark:text-slate-100">{rec.ticker}</div>
                  <div className="mt-0.5">
                    <ListingBadge listing={rec.listing} compact />
                  </div>
                </div>

                {/* Action */}
                <div className="px-3 py-3">
                  <ActionBadge action={rec.action} />
                </div>

                {/* Score bar */}
                <div className="px-3 py-3">
                  <div className="font-mono text-xs text-slate-700 dark:text-slate-300 mb-0.5">
                    {((rec.score + 1) / 2 * 100).toFixed(0)}
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-slate-200 dark:bg-slate-700">
                    <div
                      className="h-full rounded-full bg-[var(--color-primary)] transition-all"
                      style={{ width: `${Math.max(4, Math.min(100, (rec.score + 1) / 2 * 100))}%` }}
                    />
                  </div>
                </div>

                {/* Est. cost */}
                <div className="px-3 py-3 font-mono text-sm text-right tabular-nums">
                  {formatCurrency(rec.estimated_cost, rec.listing.trading_currency)}
                </div>

                {/* Weight */}
                <div className="px-3 py-3 font-mono text-sm text-right tabular-nums text-[var(--color-muted)]">
                  {(rec.suggested_weight * 100).toFixed(0)}%
                </div>

                {/* 1Y forecast */}
                <div className="px-3 py-3 font-mono text-sm text-right tabular-nums">
                  {forecast1y
                    ? formatCurrency(forecast1y.median, rec.listing.trading_currency)
                    : '—'}
                </div>

                {/* Expand icon */}
                <div className="px-2 py-3 flex items-center justify-center text-[var(--color-muted)]" aria-hidden="true">
                  {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                </div>
              </motion.div>

              {/* Expanded detail panel */}
              <AnimatePresence>
                {isExpanded && (
                  <motion.div
                    key="detail"
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.25, ease: 'easeInOut' }}
                    className="overflow-hidden border-t border-[var(--color-border)] bg-slate-50/50 dark:bg-slate-900/30"
                  >
                    <div className="grid md:grid-cols-2 gap-0 divide-y md:divide-y-0 md:divide-x divide-[var(--color-border)]">
                      <div className="p-4">
                        <h4 className="text-xs font-semibold text-[var(--color-muted)] uppercase tracking-wide mb-3">
                          Price Forecast
                        </h4>
                        <ForecastChart
                          forecasts={rec.multi_horizon_forecasts}
                          currency={rec.listing.trading_currency}
                          ticker={rec.ticker}
                        />
                      </div>
                      <div>
                        <h4 className="text-xs font-semibold text-[var(--color-muted)] uppercase tracking-wide px-4 pt-4 mb-0">
                          Explanation
                        </h4>
                        <StoryPanel recommendation={rec} />
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )
        })}
      </div>
    </div>
  )
}
