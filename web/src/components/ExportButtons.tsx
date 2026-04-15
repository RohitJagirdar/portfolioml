import { useState } from 'react'
import { Download, CheckCircle } from 'lucide-react'
import type { AnalyzeResult } from '@/types/api'
import { cn } from '@/theme/tokens'

interface Props {
  result: AnalyzeResult
}

function downloadBlob(content: string, filename: string, mime: string) {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

export function ExportButtons({ result }: Props) {
  const [toast, setToast] = useState<string | null>(null)

  function showToast(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(null), 3000)
  }

  function handleExportJSON() {
    downloadBlob(JSON.stringify(result, null, 2), 'portfolio-analysis.json', 'application/json')
    showToast('JSON exported')
  }

  function handleExportCSV() {
    const headers = [
      'ticker', 'action', 'score', 'exchange', 'currency',
      'suggested_shares', 'estimated_cost', 'suggested_weight',
      'forecast_1m_median', 'forecast_6m_median', 'forecast_1y_median', 'forecast_5y_median',
      'story',
    ]
    const rows = result.recommendations.map((r) => {
      const f = r.multi_horizon_forecasts
      return [
        r.ticker,
        r.action,
        r.score.toFixed(4),
        r.listing.exchange_display_name,
        r.listing.trading_currency,
        r.suggested_shares.toFixed(4),
        r.estimated_cost.toFixed(2),
        (r.suggested_weight * 100).toFixed(1) + '%',
        f['1m']?.median ?? '',
        f['6m']?.median ?? '',
        f['1y']?.median ?? '',
        f['5y']?.median ?? '',
        `"${r.story.replace(/"/g, '""')}"`,
      ]
    })

    const csv = [headers.join(','), ...rows.map((r) => r.join(','))].join('\n')
    downloadBlob(csv, 'portfolio-recommendations.csv', 'text/csv')
    showToast('CSV exported')
  }

  return (
    <div className="flex items-center gap-3 relative">
      <button
        type="button"
        onClick={handleExportJSON}
        className={cn(
          'inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium rounded-lg border',
          'border-[var(--color-border)] bg-[var(--color-surface)] text-slate-700 dark:text-slate-300',
          'hover:border-[var(--color-primary)] hover:text-[var(--color-primary)] transition-colors',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]'
        )}
      >
        <Download size={13} aria-hidden="true" />
        Export JSON
      </button>
      <button
        type="button"
        onClick={handleExportCSV}
        className={cn(
          'inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium rounded-lg border',
          'border-[var(--color-border)] bg-[var(--color-surface)] text-slate-700 dark:text-slate-300',
          'hover:border-[var(--color-primary)] hover:text-[var(--color-primary)] transition-colors',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]'
        )}
      >
        <Download size={13} aria-hidden="true" />
        Export CSV
      </button>

      {/* Toast */}
      {toast && (
        <span
          role="status"
          aria-live="polite"
          className="inline-flex items-center gap-1 text-xs text-green-600 dark:text-green-400 font-medium"
        >
          <CheckCircle size={12} />
          {toast}
        </span>
      )}
    </div>
  )
}
