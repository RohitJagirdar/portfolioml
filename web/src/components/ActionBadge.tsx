import { TrendingUp, TrendingDown, Minus } from 'lucide-react'
import type { Action } from '@/types/api'
import { ACTION_COLORS, cn } from '@/theme/tokens'

interface Props {
  action: Action
  size?: 'sm' | 'md'
}

const ICONS: Record<Action, React.ReactNode> = {
  buy:  <TrendingUp  size={12} aria-hidden="true" />,
  add:  <TrendingUp  size={12} aria-hidden="true" />,
  sell: <TrendingDown size={12} aria-hidden="true" />,
  trim: <TrendingDown size={12} aria-hidden="true" />,
  hold: <Minus       size={12} aria-hidden="true" />,
}

const LABELS: Record<Action, string> = {
  buy: 'BUY', sell: 'SELL', hold: 'HOLD', trim: 'TRIM', add: 'ADD',
}

export function ActionBadge({ action, size = 'md' }: Props) {
  const colors = ACTION_COLORS[action] ?? ACTION_COLORS.hold

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 font-mono font-semibold rounded-full border',
        size === 'sm' ? 'text-[10px] px-1.5 py-0.5' : 'text-xs px-2.5 py-1',
        colors.bg, colors.text, colors.border
      )}
      aria-label={`Action: ${LABELS[action]}`}
    >
      {ICONS[action]}
      {LABELS[action]}
    </span>
  )
}
