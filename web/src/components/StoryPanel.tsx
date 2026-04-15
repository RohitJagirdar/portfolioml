import { ExternalLink, BrainCircuit, BarChart2 } from 'lucide-react'
import type { Recommendation } from '@/types/api'
import { cn } from '@/theme/tokens'

interface Props {
  recommendation: Recommendation
}

export function StoryPanel({ recommendation }: Props) {
  const { story, explanation_mode, reason_evidence } = recommendation
  const isAI = explanation_mode === 'llm_rag'

  return (
    <div className="p-4 space-y-3">
      {/* Mode badge */}
      <div className="flex items-center gap-2">
        {isAI ? (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-purple-600 dark:text-purple-400 bg-purple-50 dark:bg-purple-900/30 border border-purple-200 dark:border-purple-800 px-2 py-0.5 rounded-full">
            <BrainCircuit size={10} />
            AI explanation
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--color-muted)] bg-slate-100 dark:bg-slate-800 border border-[var(--color-border)] px-2 py-0.5 rounded-full">
            <BarChart2 size={10} />
            Model-based
          </span>
        )}
      </div>

      {/* Story text */}
      <p className="text-sm text-slate-700 dark:text-slate-300 leading-relaxed">{story}</p>

      {/* Citations */}
      {reason_evidence.length > 0 && (
        <div className="space-y-1.5 pt-1 border-t border-[var(--color-border)]">
          <p className="text-xs font-medium text-[var(--color-muted)]">Sources</p>
          <ul className="space-y-1">
            {reason_evidence.map((ev, i) => (
              <li key={i} className="text-xs">
                <a
                  href={ev.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-[var(--color-primary)] hover:underline"
                >
                  <ExternalLink size={10} aria-hidden="true" />
                  {ev.title}
                  {ev.published_at && (
                    <span className="text-[var(--color-muted)] ml-1">
                      ({ev.published_at.slice(0, 10)})
                    </span>
                  )}
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Disclaimer */}
      {isAI && (
        <p className="text-[10px] italic text-[var(--color-muted)]">
          AI explanations may omit information, contain errors, or reflect the model's training data.
          They do not constitute financial advice.
        </p>
      )}
    </div>
  )
}
