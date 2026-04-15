import { RotateCcw } from 'lucide-react'
import { Stepper } from './Stepper'
import { ThemeToggle } from './ThemeToggle'
import { useStore } from '@/store/useStore'

export function Header() {
  const currentStep = useStore((s) => s.currentStep)
  const reset = useStore((s) => s.reset)

  return (
    <header className="sticky top-0 z-50 h-16 bg-[var(--color-surface)] border-b border-[var(--color-border)] shadow-sm">
      <div className="max-w-7xl mx-auto h-full px-4 flex items-center justify-between gap-4">
        {/* Logo */}
        <div className="flex items-center gap-2 shrink-0">
          <svg
            width="28"
            height="28"
            viewBox="0 0 28 28"
            fill="none"
            aria-hidden="true"
            className="text-[var(--color-primary)]"
          >
            <rect width="28" height="28" rx="6" fill="currentColor" fillOpacity="0.12" />
            <polyline
              points="4,20 9,14 13,17 18,10 24,13"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              fill="none"
            />
            <circle cx="24" cy="13" r="2" fill="currentColor" />
          </svg>
          <span className="text-base font-bold tracking-tight text-slate-900 dark:text-slate-100 [data-theme='dark']_&:text-slate-100">
            PortfolioML
          </span>
        </div>

        {/* Stepper */}
        <div className="hidden sm:flex items-center justify-center flex-1">
          <Stepper currentStep={currentStep} />
        </div>

        {/* Right actions */}
        <div className="flex items-center gap-2 shrink-0">
          <ThemeToggle />
          {currentStep === 2 && (
            <button
              onClick={reset}
              className="flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-[var(--color-muted)] hover:text-[var(--color-primary)] border border-[var(--color-border)] hover:border-[var(--color-primary)] rounded-lg transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-primary)]"
              aria-label="Start over"
            >
              <RotateCcw size={14} />
              <span className="hidden sm:inline">Start over</span>
            </button>
          )}
        </div>
      </div>

      {/* Mobile stepper */}
      <div className="sm:hidden flex justify-center pb-2">
        <Stepper currentStep={currentStep} />
      </div>
    </header>
  )
}
