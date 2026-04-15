import { useState } from 'react'
import { ChevronDown, ChevronUp, Shield } from 'lucide-react'
import type { DisclosureSnippet } from '@/types/api'

interface Props {
  snippets: DisclosureSnippet[]
  disclaimerVersion: string
}

export function DisclosureBlock({ snippets, disclaimerVersion }: Props) {
  const [expanded, setExpanded] = useState(false)

  const globalSnippet = snippets.find((s) => s.id === 'global')
  const otherSnippets = snippets.filter((s) => s.id !== 'global')

  return (
    <section
      aria-label="Legal disclosures"
      className="mt-8 rounded-xl border border-amber-200 dark:border-amber-900/50 bg-amber-50 dark:bg-amber-900/10 p-4"
    >
      <div className="flex items-start gap-2">
        <Shield size={14} className="text-amber-600 dark:text-amber-400 mt-0.5 shrink-0" aria-hidden="true" />
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-xs font-semibold text-amber-800 dark:text-amber-300 uppercase tracking-wide">
              Legal Notice
            </h3>
            <button
              type="button"
              onClick={() => setExpanded((e) => !e)}
              className="text-xs text-amber-700 dark:text-amber-400 hover:underline flex items-center gap-1"
              aria-expanded={expanded}
            >
              {expanded ? (
                <><ChevronUp size={12} />Collapse</>
              ) : (
                <><ChevronDown size={12} />Expand</>
              )}
            </button>
          </div>

          {/* Always show global snippet preview */}
          {globalSnippet && (
            <p className={`text-xs text-amber-800 dark:text-amber-300 mt-1 leading-relaxed ${!expanded ? 'line-clamp-2' : ''}`}>
              {globalSnippet.text}
            </p>
          )}

          {/* Expanded: show all snippets */}
          {expanded && otherSnippets.map((s) => (
            <div key={s.id} className="mt-3 pt-3 border-t border-amber-200 dark:border-amber-900">
              <p className="text-[11px] font-semibold text-amber-700 dark:text-amber-400 mb-1 uppercase">
                {s.id} supplement
              </p>
              <p className="text-xs text-amber-800 dark:text-amber-300 leading-relaxed">{s.text}</p>
            </div>
          ))}

          <p className="text-[10px] text-amber-600 dark:text-amber-500 mt-2">
            Disclaimer version {disclaimerVersion} · Jurisdiction snippets are templates only, not legal counsel.
          </p>
        </div>
      </div>
    </section>
  )
}
