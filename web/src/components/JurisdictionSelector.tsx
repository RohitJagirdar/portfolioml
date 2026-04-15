import { useState } from 'react'
import { Globe, X } from 'lucide-react'
import { REGION_FLAGS, cn } from '@/theme/tokens'

const COUNTRIES: Array<{ code: string; name: string }> = [
  { code: 'US', name: 'United States' },
  { code: 'GB', name: 'United Kingdom' },
  { code: 'DE', name: 'Germany' },
  { code: 'FR', name: 'France' },
  { code: 'JP', name: 'Japan' },
  { code: 'AU', name: 'Australia' },
  { code: 'CA', name: 'Canada' },
  { code: 'SG', name: 'Singapore' },
  { code: 'HK', name: 'Hong Kong' },
  { code: 'IN', name: 'India' },
  { code: 'NL', name: 'Netherlands' },
  { code: 'CH', name: 'Switzerland' },
  { code: 'SE', name: 'Sweden' },
  { code: 'BR', name: 'Brazil' },
  { code: 'ZA', name: 'South Africa' },
  { code: 'KR', name: 'South Korea' },
  { code: 'CN', name: 'China (mainland)' },
  { code: 'EU', name: 'European Union (generic)' },
]

interface Props {
  value: string | null
  onChange: (code: string | null) => void
}

function extractCountryFromLocale(locale: string): string | null {
  // e.g. "en-US" → "US", "ja-JP" → "JP"
  const parts = locale.split('-')
  if (parts.length >= 2) {
    const code = parts[parts.length - 1].toUpperCase()
    if (COUNTRIES.some((c) => c.code === code)) return code
  }
  return null
}

export function JurisdictionSelector({ value, onChange }: Props) {
  const [search, setSearch] = useState('')
  const [localeSuggestion, setLocaleSuggestion] = useState<string | null>(null)

  const filtered = COUNTRIES.filter(
    (c) =>
      c.name.toLowerCase().includes(search.toLowerCase()) ||
      c.code.toLowerCase().includes(search.toLowerCase())
  )

  const selected = value ? COUNTRIES.find((c) => c.code === value) : null

  function handleLocaleSuggestion() {
    const locale = navigator.language || ''
    const code = extractCountryFromLocale(locale)
    if (code) {
      setLocaleSuggestion(code)
    } else {
      setLocaleSuggestion('?')
    }
  }

  function confirmSuggestion() {
    if (localeSuggestion && localeSuggestion !== '?') {
      onChange(localeSuggestion)
    }
    setLocaleSuggestion(null)
  }

  return (
    <div className="space-y-2">
      <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
        Viewer region <span className="text-[var(--color-muted)] font-normal">(optional)</span>
      </label>

      <div className="relative">
        {/* Selected display / search input */}
        {selected ? (
          <div className="flex items-center gap-2 px-3 py-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] text-sm">
            <span>{REGION_FLAGS[selected.code] ?? '🌐'}</span>
            <span className="flex-1">{selected.name}</span>
            <button
              type="button"
              onClick={() => { onChange(null); setSearch('') }}
              className="text-[var(--color-muted)] hover:text-[var(--color-danger)] transition-colors"
              aria-label="Clear country selection"
            >
              <X size={14} />
            </button>
          </div>
        ) : (
          <div className="relative">
            <Globe size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--color-muted)]" aria-hidden="true" />
            <input
              type="text"
              placeholder="Search country…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className={cn(
                'w-full pl-8 pr-3 py-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)]',
                'text-sm focus:outline-none focus:ring-2 focus:ring-[var(--color-primary)] focus:border-transparent',
                'placeholder:text-[var(--color-muted)]'
              )}
              aria-label="Search for your country of residence"
            />
          </div>
        )}
      </div>

      {/* Dropdown results */}
      {!selected && search.length > 0 && (
        <ul
          role="listbox"
          aria-label="Country options"
          className="border border-[var(--color-border)] rounded-lg overflow-hidden shadow-md bg-[var(--color-surface)] max-h-44 overflow-y-auto divide-y divide-[var(--color-border)]"
        >
          {filtered.length === 0 && (
            <li className="px-3 py-2 text-sm text-[var(--color-muted)]">No results</li>
          )}
          {filtered.map((c) => (
            <li key={c.code} role="option" aria-selected={false}>
              <button
                type="button"
                className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors text-left"
                onClick={() => { onChange(c.code); setSearch('') }}
              >
                <span aria-hidden="true">{REGION_FLAGS[c.code] ?? '🌐'}</span>
                <span>{c.name}</span>
                <span className="ml-auto font-mono text-xs text-[var(--color-muted)]">{c.code}</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {/* Locale hint button */}
      {!selected && (
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleLocaleSuggestion}
            className="text-xs text-[var(--color-primary)] hover:underline"
          >
            Use browser locale hint
          </button>
          {localeSuggestion && (
            <span className="text-xs text-[var(--color-muted)]">
              {localeSuggestion === '?' ? (
                'Could not detect country from browser locale.'
              ) : (
                <>
                  Suggestion: <strong>{localeSuggestion}</strong> —{' '}
                  <button
                    type="button"
                    onClick={confirmSuggestion}
                    className="text-[var(--color-primary)] underline"
                  >
                    use this
                  </button>{' '}
                  or search above to override.
                </>
              )}
            </span>
          )}
        </div>
      )}

      <p className="text-[11px] text-[var(--color-muted)]">
        Used only for regulatory-style disclaimer text. Disclosures are templates, not legal advice.
      </p>
    </div>
  )
}
