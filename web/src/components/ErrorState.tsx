import { AlertCircle } from 'lucide-react'
import { useStore } from '@/store/useStore'
import type { ApiError } from '@/types/api'

interface ErrorStateProps {
  error: ApiError | Error | null
  onRetry?: () => void
  title?: string
}

export function ErrorState({ error, onRetry, title = 'Something went wrong' }: ErrorStateProps) {
  const reset = useStore((s) => s.reset)

  const isApiError = error && 'code' in error
  const message = error?.message ?? 'An unexpected error occurred.'
  const code = isApiError ? error.code : null
  const details = isApiError ? error.details : []

  const handleRetry = () => {
    if (onRetry) {
      onRetry()
    } else {
      reset()
    }
  }

  return (
    <div className="flex flex-col items-center justify-center py-20 px-4 text-center" role="alert" aria-live="assertive">
      <div className="w-16 h-16 rounded-full bg-red-100 dark:bg-red-900/30 flex items-center justify-center mb-4">
        <AlertCircle size={32} className="text-[var(--color-danger)]" />
      </div>

      {code && (
        <span className="inline-block px-2 py-0.5 text-xs font-mono font-medium bg-red-100 dark:bg-red-900/30 text-[var(--color-danger)] rounded mb-2">
          {code}
        </span>
      )}

      <h2 className="text-xl font-semibold text-slate-900 dark:text-slate-100 mb-2">{title}</h2>
      <p className="text-[var(--color-muted)] max-w-md mb-4">{message}</p>

      {details && details.length > 0 && (
        <ul className="mb-6 space-y-1 text-left max-w-sm w-full">
          {details.map((d, i) => (
            <li key={i} className="flex gap-2 text-sm text-[var(--color-danger)]">
              <span className="font-medium shrink-0">{d.field}:</span>
              <span>{d.message}</span>
            </li>
          ))}
        </ul>
      )}

      <button
        onClick={handleRetry}
        className="px-6 py-2.5 bg-[var(--color-primary)] hover:bg-[var(--color-primary-hover)] text-white font-semibold rounded-lg transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)] focus-visible:ring-offset-2"
      >
        Try again
      </button>
    </div>
  )
}
