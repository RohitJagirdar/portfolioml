import { useStore } from '@/store/useStore'
import { useSubmitAnalysis } from '@/hooks/useAnalysis'
import { JurisdictionSelector } from './JurisdictionSelector'
import { cn } from '@/theme/tokens'
import type { RiskProfile } from '@/types/api'

const HORIZONS = [
  { key: '1m', label: '1 Month' },
  { key: '6m', label: '6 Months' },
  { key: '1y', label: '1 Year' },
  { key: '5y', label: '5 Years' },
]

const RISK_PROFILES: { value: RiskProfile; label: string; desc: string }[] = [
  { value: 'conservative', label: 'Conservative', desc: 'Low vol, high Sharpe' },
  { value: 'balanced', label: 'Balanced', desc: 'Mixed strategy' },
  { value: 'aggressive', label: 'Aggressive', desc: 'High momentum' },
]

export function ParametersStep() {
  const params = useStore((s) => s.params)
  const setParams = useStore((s) => s.setParams)
  const setStep = useStore((s) => s.setStep)
  const portfolioFile = useStore((s) => s.portfolioFile)

  const mutation = useSubmitAnalysis()

  const toggleHorizon = (key: string) => {
    const current = params.horizons
    if (current.includes(key)) {
      if (current.length === 1) return // at least one required
      setParams({ horizons: current.filter((h) => h !== key) })
    } else {
      setParams({ horizons: [...current, key] })
    }
  }

  const handleAnalyze = () => {
    if (!portfolioFile) return
    mutation.mutate({ file: portfolioFile, params })
  }

  const errorMsg = mutation.error
    ? (mutation.error as any)?.apiError?.message ?? 'Submission failed. Please try again.'
    : null

  return (
    <div className="max-w-xl mx-auto space-y-8 py-8">
      <div className="text-center space-y-1">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Parameters</h1>
        <p className="text-sm text-[var(--color-muted)]">Configure your analysis constraints.</p>
      </div>

      {/* Investment */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wide">
          Investment
        </h2>

        <div className="grid grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label htmlFor="budget" className="block text-sm font-medium text-slate-700 dark:text-slate-300">
              Budget
              <span className="ml-1 text-xs text-[var(--color-muted)] font-normal">(native currency)</span>
            </label>
            <div className="relative">
              <span className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--color-muted)] text-sm" aria-hidden="true">$</span>
              <input
                id="budget"
                type="number"
                min={1}
                step={100}
                value={params.budget}
                onChange={(e) => setParams({ budget: Math.max(1, Number(e.target.value)) })}
                className={cn(
                  'w-full pl-7 pr-3 py-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)]',
                  'text-sm font-mono focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] focus:border-transparent'
                )}
              />
            </div>
            <p className="text-[11px] text-[var(--color-muted)]">No FX conversion — use your portfolio's native currency.</p>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="num-stocks" className="block text-sm font-medium text-slate-700 dark:text-slate-300">
              Target stocks
            </label>
            <input
              id="num-stocks"
              type="number"
              min={1}
              max={50}
              value={params.num_stocks}
              onChange={(e) => setParams({ num_stocks: Math.min(50, Math.max(1, Number(e.target.value))) })}
              className={cn(
                'w-full px-3 py-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)]',
                'text-sm font-mono focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] focus:border-transparent'
              )}
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="num-recs" className="block text-sm font-medium text-slate-700 dark:text-slate-300">
            Recommendations — {params.num_recommendations}
          </label>
          <input
            id="num-recs"
            type="range"
            min={1}
            max={Math.min(20, params.num_stocks)}
            value={params.num_recommendations}
            onChange={(e) => setParams({ num_recommendations: Number(e.target.value) })}
            className="w-full accent-[var(--color-primary)]"
            aria-valuemin={1}
            aria-valuemax={20}
            aria-valuenow={params.num_recommendations}
          />
          <div className="flex justify-between text-[11px] text-[var(--color-muted)]">
            <span>1</span><span>20</span>
          </div>
        </div>
      </section>

      {/* Strategy */}
      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wide">
          Risk profile
        </h2>
        <div className="grid grid-cols-3 gap-2" role="group" aria-label="Risk profile">
          {RISK_PROFILES.map((rp) => (
            <button
              key={rp.value}
              type="button"
              role="radio"
              aria-checked={params.risk_profile === rp.value}
              onClick={() => setParams({ risk_profile: rp.value })}
              className={cn(
                'flex flex-col items-center gap-0.5 px-3 py-2.5 rounded-xl border text-sm font-medium transition-all',
                'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
                params.risk_profile === rp.value
                  ? 'border-[var(--color-primary)] bg-blue-50 dark:bg-blue-900/20 text-[var(--color-primary)]'
                  : 'border-[var(--color-border)] bg-[var(--color-surface)] text-slate-600 dark:text-slate-400 hover:border-slate-400'
              )}
            >
              {rp.label}
              <span className="text-[10px] font-normal text-[var(--color-muted)]">{rp.desc}</span>
            </button>
          ))}
        </div>
      </section>

      {/* Horizons */}
      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wide">
          Forecast horizons
        </h2>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Forecast horizons">
          {HORIZONS.map((h) => {
            const active = params.horizons.includes(h.key)
            return (
              <button
                key={h.key}
                type="button"
                role="checkbox"
                aria-checked={active}
                onClick={() => toggleHorizon(h.key)}
                className={cn(
                  'px-4 py-1.5 rounded-full border text-sm font-medium transition-all',
                  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
                  active
                    ? 'border-[var(--color-primary)] bg-blue-50 dark:bg-blue-900/20 text-[var(--color-primary)]'
                    : 'border-[var(--color-border)] text-[var(--color-muted)] hover:border-slate-400'
                )}
              >
                {h.label}
              </button>
            )
          })}
        </div>
      </section>

      {/* Options */}
      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wide">
          Options
        </h2>
        <label className="flex items-center justify-between gap-3 cursor-pointer">
          <div>
            <p className="text-sm font-medium text-slate-700 dark:text-slate-300">New names only</p>
            <p className="text-xs text-[var(--color-muted)]">Exclude tickers already in your portfolio from recommendations</p>
          </div>
          <div
            role="switch"
            aria-checked={params.new_names_only}
            tabIndex={0}
            onClick={() => setParams({ new_names_only: !params.new_names_only })}
            onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setParams({ new_names_only: !params.new_names_only }) }}
            className={cn(
              'w-10 h-6 rounded-full transition-colors cursor-pointer shrink-0',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
              params.new_names_only ? 'bg-[var(--color-primary)]' : 'bg-slate-300 dark:bg-slate-600'
            )}
          >
            <div className={cn(
              'w-4 h-4 rounded-full bg-white shadow transition-transform mt-1',
              params.new_names_only ? 'translate-x-5' : 'translate-x-1'
            )} />
          </div>
        </label>
      </section>

      {/* Jurisdiction */}
      <JurisdictionSelector
        value={params.viewer_country_code}
        onChange={(code) => setParams({
          viewer_country_code: code,
          viewer_country_source: code ? 'manual' : 'unspecified',
        })}
      />

      {/* Error */}
      {errorMsg && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg px-3 py-2">
          {errorMsg}
        </p>
      )}

      {/* Navigation */}
      <div className="flex items-center justify-between gap-4 pt-2">
        <button
          type="button"
          onClick={() => setStep(0)}
          className="text-sm text-[var(--color-muted)] hover:text-slate-700 dark:hover:text-slate-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)] rounded px-2 py-1"
        >
          ← Back
        </button>

        <button
          type="button"
          disabled={mutation.isPending}
          onClick={handleAnalyze}
          className={cn(
            'px-8 py-2.5 rounded-xl text-sm font-semibold transition-all duration-150',
            'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
            mutation.isPending
              ? 'bg-slate-200 dark:bg-slate-700 text-[var(--color-muted)] cursor-wait'
              : 'bg-[var(--color-primary)] text-white hover:bg-[var(--color-primary-hover)] shadow-sm'
          )}
          aria-busy={mutation.isPending}
        >
          {mutation.isPending ? 'Submitting…' : 'Analyze →'}
        </button>
      </div>
    </div>
  )
}
