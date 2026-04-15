interface EmptyStateProps {
  title?: string
  description?: string
}

export function EmptyState({
  title = 'No recommendations generated',
  description = 'The analysis completed but did not produce any recommendations. Try adjusting your parameters — increasing the budget, changing the risk profile, or allowing existing holdings.',
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-16 px-4 text-center">
      <div className="mb-4" aria-hidden="true">
        <svg
          width="80"
          height="80"
          viewBox="0 0 80 80"
          fill="none"
          className="mx-auto"
        >
          <circle cx="40" cy="40" r="36" fill="var(--color-border)" fillOpacity="0.5" />
          <path
            d="M24 52 L32 40 L40 45 L52 28 L60 34"
            stroke="var(--color-muted)"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
            fill="none"
          />
          <line
            x1="30"
            y1="56"
            x2="50"
            y2="56"
            stroke="var(--color-muted)"
            strokeWidth="2"
            strokeLinecap="round"
            strokeDasharray="4 4"
          />
          <circle cx="60" cy="34" r="4" fill="var(--color-muted)" fillOpacity="0.4" />
        </svg>
      </div>
      <h3 className="text-lg font-semibold text-slate-700 dark:text-slate-300 mb-2">{title}</h3>
      <p className="text-sm text-[var(--color-muted)] max-w-sm">{description}</p>
    </div>
  )
}
