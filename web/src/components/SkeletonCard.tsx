interface SkeletonCardProps {
  progressPct?: number
}

function SkeletonRow() {
  return (
    <div className="flex items-center gap-3 py-3">
      <div className="w-10 h-10 rounded-lg bg-slate-200 dark:bg-slate-700 relative overflow-hidden">
        <div className="absolute inset-0 shimmer-bg" />
      </div>
      <div className="flex-1 space-y-2">
        <div className="h-4 bg-slate-200 dark:bg-slate-700 rounded relative overflow-hidden w-2/3">
          <div className="absolute inset-0 shimmer-bg" />
        </div>
        <div className="h-3 bg-slate-200 dark:bg-slate-700 rounded relative overflow-hidden w-1/2">
          <div className="absolute inset-0 shimmer-bg" />
        </div>
      </div>
      <div className="h-6 w-16 bg-slate-200 dark:bg-slate-700 rounded-full relative overflow-hidden">
        <div className="absolute inset-0 shimmer-bg" />
      </div>
      <div className="h-4 w-20 bg-slate-200 dark:bg-slate-700 rounded relative overflow-hidden">
        <div className="absolute inset-0 shimmer-bg" />
      </div>
    </div>
  )
}

export function SkeletonCard({ progressPct = 0 }: SkeletonCardProps) {
  return (
    <div
      className="bg-[var(--color-surface)] rounded-xl border border-[var(--color-border)] p-5 space-y-4"
      role="status"
      aria-label="Loading analysis results"
      aria-live="polite"
    >
      {/* Progress bar */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-sm">
          <div className="h-4 w-32 bg-slate-200 dark:bg-slate-700 rounded relative overflow-hidden">
            <div className="absolute inset-0 shimmer-bg" />
          </div>
          <span className="text-xs font-mono text-[var(--color-muted)] font-medium">
            {Math.round(progressPct)}%
          </span>
        </div>
        <div className="h-2 bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
          <div
            className="h-full bg-[var(--color-primary)] rounded-full transition-all duration-500 ease-out"
            style={{ width: `${Math.max(progressPct, 3)}%` }}
          />
        </div>
      </div>

      {/* Skeleton rows */}
      <div className="divide-y divide-[var(--color-border)]">
        <SkeletonRow />
        <SkeletonRow />
        <SkeletonRow />
      </div>

      <span className="sr-only">Analyzing your portfolio, please wait…</span>
    </div>
  )
}
