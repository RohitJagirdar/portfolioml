// One horizontal bar per horizon: the shaded span is the 5th–95th percentile price,
// the dark tick is the median, and the dashed line is today's price.
// Plain divs positioned with percentages, so there is no chart library to learn.

import type { Pick } from '../api'
import { inr } from '../format'

const HORIZONS = [
  ['1m', '1 month'],
  ['6m', '6 months'],
  ['1y', '1 year'],
] as const

interface Props {
  price: number
  forecasts: Pick['forecasts']
}

export function ForecastChart({ price, forecasts }: Props) {
  // Every bar shares one scale, from the lowest low to the highest high.
  const all = HORIZONS.flatMap(([key]) => [forecasts[key].low, forecasts[key].high])
  const min = Math.min(price, ...all)
  const max = Math.max(price, ...all)
  const position = (value: number) => `${((value - min) / (max - min)) * 100}%`

  return (
    <div className="space-y-4">
      {HORIZONS.map(([key, label]) => {
        const f = forecasts[key]
        return (
          <div key={key}>
            <div className="mb-1 flex justify-between text-xs text-slate-500">
              <span>{label}</span>
              <span className="tabular-nums">
                {inr(f.low)} – <strong>{inr(f.median)}</strong> – {inr(f.high)}
              </span>
            </div>
            <div className="relative h-4 rounded bg-slate-100 dark:bg-slate-800">
              <div
                className="absolute inset-y-0 rounded bg-blue-200 dark:bg-blue-900"
                style={{ left: position(f.low), right: `calc(100% - ${position(f.high)})` }}
              />
              <div
                className="absolute inset-y-0 w-0.5 bg-blue-700 dark:bg-blue-300"
                style={{ left: position(f.median) }}
              />
              <div
                className="absolute -inset-y-1 border-l border-dashed border-slate-500"
                style={{ left: position(price) }}
              />
            </div>
          </div>
        )
      })}
      <p className="text-xs text-slate-500">
        Dashed line: today ({inr(price)}). Shaded: 90% range. Tick: median.
      </p>
    </div>
  )
}
