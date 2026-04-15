export const ACTION_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  buy:  { bg: 'bg-green-100 dark:bg-green-900/30', text: 'text-green-700 dark:text-green-400', border: 'border-green-200 dark:border-green-800' },
  sell: { bg: 'bg-red-100 dark:bg-red-900/30',   text: 'text-red-700 dark:text-red-400',   border: 'border-red-200 dark:border-red-800'   },
  hold: { bg: 'bg-slate-100 dark:bg-slate-800',  text: 'text-slate-600 dark:text-slate-300', border: 'border-slate-200 dark:border-slate-700' },
  trim: { bg: 'bg-amber-100 dark:bg-amber-900/30', text: 'text-amber-700 dark:text-amber-400', border: 'border-amber-200 dark:border-amber-800' },
  add:  { bg: 'bg-blue-100 dark:bg-blue-900/30', text: 'text-blue-700 dark:text-blue-400',  border: 'border-blue-200 dark:border-blue-800'  },
}

export const CONFIDENCE_COLORS: Record<string, string> = {
  high:   'bg-green-500',
  medium: 'bg-amber-500',
  low:    'bg-red-500',
}

export const REGION_FLAGS: Record<string, string> = {
  US: '🇺🇸', GB: '🇬🇧', DE: '🇩🇪', JP: '🇯🇵', AU: '🇦🇺',
  FR: '🇫🇷', CA: '🇨🇦', SG: '🇸🇬', HK: '🇭🇰', IN: '🇮🇳',
  NL: '🇳🇱', CH: '🇨🇭', SE: '🇸🇪', BR: '🇧🇷', ZA: '🇿🇦',
  KR: '🇰🇷', CN: '🇨🇳', EU: '🇪🇺',
}

export function cn(...classes: (string | undefined | null | false)[]): string {
  return classes.filter(Boolean).join(' ')
}

export function formatCurrency(value: number, currency: string): string {
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value)
  } catch {
    return `${currency} ${value.toFixed(2)}`
  }
}

export function formatPercent(value: number, decimals = 1): string {
  return `${value >= 0 ? '+' : ''}${value.toFixed(decimals)}%`
}

export function formatNumber(value: number, decimals = 2): string {
  return value.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
}
