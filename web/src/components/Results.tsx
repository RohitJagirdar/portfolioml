// Step 3: everything the analysis returned. Each section is its own component below.

import { useState } from 'react'
import type { Action, Holding, Pick, Result } from '../api'
import { inr, pct, score } from '../format'
import { ForecastChart } from './ForecastChart'

interface Props {
  result: Result
  onStartOver: () => void
}

export function Results({ result, onStartOver }: Props) {
  return (
    <div className="space-y-6">
      <Summary result={result} onStartOver={onStartOver} />
      <PicksSection picks={result.picks} />
      <HoldingsSection holdings={result.holdings} />
      {result.warnings.length > 0 && (
        <details className="card text-sm">
          <summary className="cursor-pointer">{result.warnings.length} warnings</summary>
          <ul className="mt-2 list-disc pl-5 text-slate-500">
            {result.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </details>
      )}
      <p className="text-xs text-slate-500">{result.disclaimer}</p>
    </div>
  )
}

function Summary({ result, onStartOver }: Props) {
  return (
    <div className="card flex flex-wrap items-center justify-between gap-4">
      <dl className="flex flex-wrap gap-8">
        <Stat label="Budget" value={inr(result.budget)} />
        <Stat label="Invested in picks" value={inr(result.invested)} />
        <Stat label="Cash left" value={inr(result.cash_left)} />
        <Stat label="Prices as of" value={result.as_of} />
      </dl>
      <button className="button-secondary" onClick={onStartOver}>
        Start over
      </button>
    </div>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-sm text-slate-500">{label}</dt>
      <dd className="text-lg font-semibold tabular-nums">{value}</dd>
    </div>
  )
}

function PicksSection({ picks }: { picks: Pick[] }) {
  const [selected, setSelected] = useState(picks[0]?.ticker)
  const pick = picks.find((p) => p.ticker === selected)

  return (
    <section className="card">
      <h2 className="mb-1 text-lg font-semibold">New stocks to consider</h2>
      <p className="mb-4 text-sm text-slate-500">
        Highest-scoring NIFTY 100 stocks you don't own. Click a row for details.
      </p>
      {picks.length === 0 ? (
        <p>No stock scored above zero for this risk profile.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="table">
            <thead>
              <tr>
                <th>Stock</th>
                <th>Score</th>
                <th>Price</th>
                <th>Shares</th>
                <th>Cost</th>
                <th>1-month</th>
                <th>3-month</th>
              </tr>
            </thead>
            <tbody>
              {picks.map((p) => (
                <tr
                  key={p.ticker}
                  onClick={() => setSelected(p.ticker)}
                  className={`cursor-pointer ${p.ticker === selected ? 'bg-blue-50 dark:bg-blue-950' : ''}`}
                >
                  <td className="font-medium">{p.ticker}</td>
                  <td>{score(p.score)}</td>
                  <td>{inr(p.price)}</td>
                  <td>{p.shares}</td>
                  <td>{inr(p.cost)}</td>
                  <td>{pct(p.features.momentum_1m)}</td>
                  <td>{pct(p.features.momentum_3m)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {pick && (
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <div>
            <h3 className="mb-2 font-semibold">Why {pick.ticker}?</h3>
            <p className="text-sm leading-relaxed">{pick.explanation}</p>
          </div>
          <div>
            <h3 className="mb-2 font-semibold">Price range implied by the last year</h3>
            <ForecastChart price={pick.price} forecasts={pick.forecasts} />
          </div>
        </div>
      )}
    </section>
  )
}

const ACTION_STYLE: Record<Action, string> = {
  add: 'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200',
  hold: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
  trim: 'bg-amber-100 text-amber-800 dark:bg-amber-900 dark:text-amber-200',
  sell: 'bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200',
}

function HoldingsSection({ holdings }: { holdings: Holding[] }) {
  return (
    <section className="card">
      <h2 className="mb-1 text-lg font-semibold">Your holdings</h2>
      <p className="mb-4 text-sm text-slate-500">
        Score above +0.25 → add, above −0.10 → hold, above −0.30 → trim, otherwise sell.
      </p>
      <div className="overflow-x-auto">
        <table className="table">
          <thead>
            <tr>
              <th>Stock</th>
              <th>Shares</th>
              <th>Price</th>
              <th>Value</th>
              <th>Weight</th>
              <th>Gain</th>
              <th>Score</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {holdings.map((h) => (
              <tr key={h.ticker}>
                <td className="font-medium">{h.ticker}</td>
                <td>{h.shares}</td>
                <td>{inr(h.price)}</td>
                <td>{inr(h.value)}</td>
                <td>{pct(h.weight, false)}</td>
                <td>{pct(h.pnl_pct)}</td>
                <td>{score(h.score)}</td>
                <td>
                  {h.action ? (
                    <span
                      className={`rounded px-2 py-0.5 text-xs font-semibold uppercase ${ACTION_STYLE[h.action]}`}
                    >
                      {h.action}
                    </span>
                  ) : (
                    <span className="text-slate-400">no data</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
