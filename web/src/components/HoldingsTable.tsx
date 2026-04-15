import type { PortfolioHolding, Action } from '@/types/api'
import { ListingBadge } from './ListingBadge'
import { ActionBadge } from './ActionBadge'
import { formatCurrency, formatPercent, cn } from '@/theme/tokens'

interface Props {
  holdings: PortfolioHolding[]
  portfolioActions: Record<string, Action>
}

export function HoldingsTable({ holdings, portfolioActions }: Props) {
  if (holdings.length === 0) {
    return (
      <p className="text-sm text-[var(--color-muted)] italic py-4">No holdings found in CSV.</p>
    )
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-[var(--color-border)]">
      <table className="w-full text-sm" role="table" aria-label="Current portfolio holdings">
        <thead>
          <tr className="border-b border-[var(--color-border)] bg-slate-50 dark:bg-slate-900/50">
            {['Ticker', 'Exchange', 'Shares', 'Avg Cost', 'Current Value', 'P&L', 'Weight', 'Action'].map((h) => (
              <th key={h} scope="col" className="px-4 py-2.5 text-left text-xs font-semibold text-[var(--color-muted)] uppercase tracking-wide whitespace-nowrap">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--color-border)]">
          {holdings.map((h) => {
            const action = (portfolioActions[h.ticker] ?? 'hold') as Action
            const pnlPositive = (h.unrealized_pnl ?? 0) >= 0

            return (
              <tr
                key={h.ticker}
                className="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors"
              >
                {/* Ticker */}
                <td className="px-4 py-3">
                  <span className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                    {h.ticker}
                  </span>
                </td>

                {/* Exchange */}
                <td className="px-4 py-3">
                  <ListingBadge listing={h.listing} compact />
                </td>

                {/* Shares */}
                <td className="px-4 py-3 font-mono text-right tabular-nums">
                  {h.shares.toLocaleString()}
                </td>

                {/* Avg cost */}
                <td className="px-4 py-3 font-mono text-right tabular-nums text-[var(--color-muted)]">
                  {h.avg_cost != null
                    ? formatCurrency(h.avg_cost, h.listing.trading_currency)
                    : '—'}
                </td>

                {/* Current value */}
                <td className="px-4 py-3 font-mono text-right tabular-nums">
                  {h.current_value != null
                    ? formatCurrency(h.current_value, h.listing.trading_currency)
                    : '—'}
                </td>

                {/* P&L */}
                <td className={cn('px-4 py-3 font-mono text-right tabular-nums', pnlPositive ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400')}>
                  {h.unrealized_pnl != null ? (
                    <>
                      <span aria-hidden="true">{pnlPositive ? '▲' : '▼'} </span>
                      {formatCurrency(Math.abs(h.unrealized_pnl), h.listing.trading_currency)}
                      {h.unrealized_pnl_pct != null && (
                        <span className="ml-1 text-xs">
                          ({formatPercent(h.unrealized_pnl_pct * 100)})
                        </span>
                      )}
                    </>
                  ) : '—'}
                </td>

                {/* Weight */}
                <td className="px-4 py-3 font-mono text-right tabular-nums text-[var(--color-muted)]">
                  {h.current_weight != null
                    ? `${(h.current_weight * 100).toFixed(1)}%`
                    : '—'}
                </td>

                {/* Action */}
                <td className="px-4 py-3">
                  <ActionBadge action={action} size="sm" />
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
