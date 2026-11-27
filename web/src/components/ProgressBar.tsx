// Step 2: shown while the backend job runs. The first run downloads ~100 price histories.

export function ProgressBar({ percent, step }: { percent: number; step: string }) {
  return (
    <div className="card" role="status">
      <p className="mb-2 font-medium">{step}…</p>
      <div className="h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
        <div className="h-full bg-blue-600 transition-all" style={{ width: `${percent}%` }} />
      </div>
      <p className="mt-2 text-sm text-slate-500">
        The first run can take up to a minute while prices download; later runs use the cache.
      </p>
    </div>
  )
}
