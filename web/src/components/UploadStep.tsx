import { useState, useRef, useCallback } from 'react'
import { Upload, FileCheck, X, AlertCircle } from 'lucide-react'
import { useStore } from '@/store/useStore'
import { cn } from '@/theme/tokens'

const SAMPLE_CSV = `ticker,shares,avg_cost
AAPL,10,155.50
MSFT,5,320.00
GOOGL,3,2800.00
VOD.L,200,80.50
`

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function UploadStep() {
  const portfolioFile = useStore((s) => s.portfolioFile)
  const setPortfolioFile = useStore((s) => s.setPortfolioFile)
  const setStep = useStore((s) => s.setStep)

  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const validateAndSet = useCallback((file: File) => {
    setError(null)
    if (!file.name.toLowerCase().endsWith('.csv') && file.type !== 'text/csv') {
      setError('Please upload a .csv file.')
      return
    }
    if (file.size > 1_048_576) {
      setError(`File is ${formatBytes(file.size)} — maximum is 1 MB.`)
      return
    }
    setPortfolioFile(file)
  }, [setPortfolioFile])

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    const file = e.dataTransfer.files[0]
    if (file) validateAndSet(file)
  }, [validateAndSet])

  const onInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) validateAndSet(file)
  }

  const loadSample = () => {
    const blob = new Blob([SAMPLE_CSV], { type: 'text/csv' })
    const file = new File([blob], 'sample_portfolio.csv', { type: 'text/csv' })
    validateAndSet(file)
  }

  return (
    <div className="max-w-xl mx-auto space-y-6 py-8">
      <div className="text-center space-y-1">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Upload Portfolio</h1>
        <p className="text-sm text-[var(--color-muted)]">
          Upload a CSV of your holdings to get ML-driven recommendations.
        </p>
      </div>

      {/* Drop zone */}
      <div
        role="button"
        tabIndex={0}
        aria-label="Drop CSV file here or click to browse"
        className={cn(
          'relative border-2 border-dashed rounded-2xl p-10 text-center transition-all duration-150 cursor-pointer',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
          dragging
            ? 'border-[var(--color-primary)] bg-blue-50 dark:bg-blue-900/10'
            : portfolioFile
            ? 'border-green-400 dark:border-green-600 bg-green-50 dark:bg-green-900/10'
            : 'border-[var(--color-border)] hover:border-[var(--color-primary)] bg-[var(--color-surface)]'
        )}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click() }}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv,text/csv"
          className="sr-only"
          onChange={onInputChange}
          aria-label="Choose CSV file"
        />

        {portfolioFile ? (
          <div className="space-y-2">
            <FileCheck size={36} className="mx-auto text-green-500 dark:text-green-400" aria-hidden="true" />
            <p className="font-medium text-slate-800 dark:text-slate-200">{portfolioFile.name}</p>
            <p className="text-sm text-[var(--color-muted)]">{formatBytes(portfolioFile.size)}</p>
            <button
              type="button"
              onClick={(e) => { e.stopPropagation(); setPortfolioFile(null) }}
              className="inline-flex items-center gap-1 text-xs text-[var(--color-muted)] hover:text-[var(--color-danger)] mt-1"
              aria-label="Remove file"
            >
              <X size={12} />Remove
            </button>
          </div>
        ) : (
          <div className="space-y-2">
            <Upload size={36} className="mx-auto text-[var(--color-muted)]" aria-hidden="true" />
            <p className="text-slate-700 dark:text-slate-300 font-medium">
              {dragging ? 'Drop it here!' : 'Drag & drop or click to browse'}
            </p>
            <p className="text-xs text-[var(--color-muted)]">Max 1 MB · Max 500 rows · CSV format</p>
          </div>
        )}
      </div>

      {/* Error */}
      {error && (
        <div role="alert" className="flex items-start gap-2 text-sm text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg px-3 py-2">
          <AlertCircle size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
          {error}
        </div>
      )}

      {/* CSV schema hint */}
      <details className="text-xs text-[var(--color-muted)] border border-[var(--color-border)] rounded-lg overflow-hidden">
        <summary className="px-3 py-2 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800 select-none">
          CSV column reference
        </summary>
        <div className="px-3 pb-3 pt-1 space-y-1">
          <p><strong>Required:</strong> <code className="font-mono">ticker</code>, <code className="font-mono">shares</code></p>
          <p><strong>Optional:</strong> <code className="font-mono">avg_cost</code>, <code className="font-mono">isin</code>, <code className="font-mono">exchange_mic</code>, <code className="font-mono">yahoo_symbol</code></p>
          <p className="mt-1 italic">Optional columns improve exchange/currency auto-detection accuracy.</p>
        </div>
      </details>

      {/* Actions */}
      <div className="flex items-center justify-between gap-4">
        <button
          type="button"
          onClick={loadSample}
          className="text-sm text-[var(--color-primary)] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)] rounded"
        >
          Try sample CSV
        </button>

        <button
          type="button"
          disabled={!portfolioFile}
          onClick={() => setStep(1)}
          className={cn(
            'px-6 py-2.5 rounded-xl text-sm font-semibold transition-all duration-150',
            'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]',
            portfolioFile
              ? 'bg-[var(--color-primary)] text-white hover:bg-[var(--color-primary-hover)] shadow-sm'
              : 'bg-slate-200 dark:bg-slate-700 text-[var(--color-muted)] cursor-not-allowed'
          )}
          aria-disabled={!portfolioFile}
        >
          Next →
        </button>
      </div>
    </div>
  )
}
