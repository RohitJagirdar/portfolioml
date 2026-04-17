import { useState } from 'react'
import { AlertTriangle, ChevronDown, ChevronUp, ArrowLeftRight } from 'lucide-react'
import { useStore } from '@/store/useStore'
import { useJobPolling } from '@/hooks/useAnalysis'
import { HoldingsTable } from './HoldingsTable'
import { RecommendationsTable } from './RecommendationsTable'
import { DisclosureBlock } from './DisclosureBlock'
import { ExportButtons } from './ExportButtons'
import { SkeletonCard } from './SkeletonCard'
import { ErrorState } from './ErrorState'
import { CurrencyConverter } from './CurrencyConverter'

export function ResultsDashboard() {
  const jobId = useStore((s) => s.jobId)
  const result = useStore((s) => s.result)
  const reset = useStore((s) => s.reset)
  const { data: job, isError } = useJobPolling(jobId)
  const [converterOpen, setConverterOpen] = useState(false)

  if (isError) {
    return (
      <ErrorState
        error={new Error('Could not reach the API. Make sure the backend is running.')}
        title="Connection error"
        onRetry={reset}
      />
    )
  }

  if (!job || job.status === 'pending' || job.status === 'running') {
    const pct = job?.progress_pct ?? 0
    return (
      <div className="space-y-6" aria-live="polite" aria-label="Analysis in progress">
        <div className="text-center space-y-2">
          <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
            Analysing portfolio… {pct}%
          </p>
          <div className="max-w-xs mx-auto h-1.5 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
            <div
              className="h-full rounded-full bg-[var(--color-primary)] transition-all duration-500"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
      </div>
    )
  }

  if (job.status === 'failed' || !result) {
    const errMsg = job.error?.message ?? 'Analysis failed. Please try again.'
    return (
      <ErrorState error={job.error ? { ...job.error, name: 'Error' } : new Error(errMsg)} title="Analysis failed" onRetry={reset} />
    )
  }

  const { portfolio_holdings, recommendations, portfolio_actions, portfolio_listing_summary, disclosure_snippets, disclaimer_version } = result

  return (
    <div className="space-y-8" aria-live="polite">
      {/* Mixed venue banner */}
      {portfolio_listing_summary.mixed_venues && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-200 dark:border-amber-900 bg-amber-50 dark:bg-amber-900/10 px-4 py-3">
          <AlertTriangle size={14} className="text-amber-600 dark:text-amber-400 mt-0.5 shrink-0" aria-hidden="true" />
          <p className="text-sm text-amber-800 dark:text-amber-300">
            <strong>Mixed venues:</strong> Portfolio spans{' '}
            {portfolio_listing_summary.regions.join(', ')} ·
            Currencies: {portfolio_listing_summary.currencies.join(', ')} ·
            No FX conversion applied — costs shown in each instrument's native currency.
          </p>
        </div>
      )}

      {/* Holdings */}
      <section>
        <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100 mb-3">
          Your Holdings
        </h2>
        <HoldingsTable holdings={portfolio_holdings} portfolioActions={portfolio_actions} />
      </section>

      {/* Recommendations */}
      <section>
        <div className="flex items-center justify-between mb-3 gap-4 flex-wrap">
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
            Recommendations
          </h2>
          <ExportButtons result={result} />
        </div>
        <RecommendationsTable recommendations={recommendations} />
      </section>

      {/* Currency Converter */}
      <section>
        <button
          onClick={() => setConverterOpen(o => !o)}
          className="w-full flex items-center justify-between px-4 py-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800/60 hover:bg-slate-50 dark:hover:bg-slate-700/40 transition-colors"
        >
          <div className="flex items-center gap-2">
            <ArrowLeftRight size={15} className="text-[var(--color-primary)]" />
            <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Currency Converter
            </span>
            <span className="text-xs text-slate-400">— 35 currencies · live rates</span>
          </div>
          {converterOpen ? <ChevronUp size={15} className="text-slate-400" /> : <ChevronDown size={15} className="text-slate-400" />}
        </button>
        {converterOpen && (
          <div className="mt-3">
            <CurrencyConverter />
          </div>
        )}
      </section>

      {/* Disclosures */}
      <DisclosureBlock snippets={disclosure_snippets} disclaimerVersion={disclaimer_version} />
    </div>
  )
}
