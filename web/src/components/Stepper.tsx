import { Check } from 'lucide-react'
import { cn } from '@/theme/tokens'

const STEPS = ['Upload', 'Parameters', 'Results'] as const

interface StepperProps {
  currentStep: 0 | 1 | 2
}

export function Stepper({ currentStep }: StepperProps) {
  return (
    <nav aria-label="Progress steps" className="flex items-center gap-0">
      {STEPS.map((label, index) => {
        const stepNum = index as 0 | 1 | 2
        const isCompleted = currentStep > stepNum
        const isCurrent = currentStep === stepNum
        const isFuture = currentStep < stepNum

        return (
          <div key={label} className="flex items-center">
            <div className="flex flex-col items-center">
              <div
                role="listitem"
                aria-label={`Step ${index + 1}: ${label}${isCompleted ? ' (completed)' : isCurrent ? ' (current)' : ''}`}
                className={cn(
                  'w-8 h-8 rounded-full flex items-center justify-center text-sm font-semibold border-2 transition-all duration-200',
                  isCompleted &&
                    'bg-[var(--color-primary)] border-[var(--color-primary)] text-white',
                  isCurrent &&
                    'bg-[var(--color-primary)] border-[var(--color-primary)] text-white',
                  isFuture &&
                    'bg-transparent border-[var(--color-border)] text-[var(--color-muted)]'
                )}
              >
                {isCompleted ? (
                  <Check size={14} strokeWidth={3} />
                ) : (
                  <span>{index + 1}</span>
                )}
              </div>
              <span
                className={cn(
                  'mt-1 text-xs font-medium whitespace-nowrap',
                  (isCompleted || isCurrent) ? 'text-[var(--color-primary)]' : 'text-[var(--color-muted)]'
                )}
              >
                {label}
              </span>
            </div>

            {index < STEPS.length - 1 && (
              <div
                className={cn(
                  'w-12 h-0.5 mb-4 mx-1 transition-colors duration-200',
                  currentStep > stepNum
                    ? 'bg-[var(--color-primary)]'
                    : 'bg-[var(--color-border)]'
                )}
                aria-hidden="true"
              />
            )}
          </div>
        )
      })}
    </nav>
  )
}
