import {
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts'
import type { HorizonForecast } from '@/types/api'
import { formatCurrency } from '@/theme/tokens'

interface Props {
  forecasts: Record<string, HorizonForecast>
  currency: string
  ticker: string
}

const HORIZON_ORDER = ['1m', '6m', '1y', '5y']

export function ForecastChart({ forecasts, currency, ticker }: Props) {
  const ordered = HORIZON_ORDER.filter((h) => h in forecasts)

  const data = ordered.map((key) => {
    const f = forecasts[key]
    return {
      label: f.label,
      key,
      lower: f.lower,
      median: f.median,
      upper: f.upper,
      band: [f.lower, f.upper] as [number, number],
    }
  })

  // For the area chart, we need [lower, upper] as a range
  const chartData = ordered.map((key) => {
    const f = forecasts[key]
    return {
      label: f.label,
      lower: f.lower,
      median: f.median,
      upper: f.upper,
      // Recharts area with two data keys for the band
      lowerVal: f.lower,
      upperVal: f.upper,
    }
  })

  const allValues = chartData.flatMap((d) => [d.lower, d.upper])
  const yMin = Math.floor(Math.min(...allValues) * 0.93)
  const yMax = Math.ceil(Math.max(...allValues) * 1.07)

  const scenarioKey = '5y'
  const hasScenario = scenarioKey in forecasts

  const fmtY = (v: number) => {
    if (v >= 1000) return `${(v / 1000).toFixed(1)}k`
    return v.toFixed(0)
  }

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null
    const d = chartData.find((r) => r.label === label)
    if (!d) return null
    return (
      <div className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] shadow-lg px-3 py-2 text-sm">
        <p className="font-semibold mb-1">{label}</p>
        <p className="text-green-600 dark:text-green-400">↑ {formatCurrency(d.upper, currency)}</p>
        <p className="text-[var(--color-primary)] font-medium">● {formatCurrency(d.median, currency)}</p>
        <p className="text-red-500 dark:text-red-400">↓ {formatCurrency(d.lower, currency)}</p>
      </div>
    )
  }

  return (
    <div className="w-full">
      <ResponsiveContainer width="100%" height={260}>
        <ComposedChart data={chartData} margin={{ top: 8, right: 16, bottom: 4, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" opacity={0.6} />
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: 'var(--color-muted)', fontFamily: 'IBM Plex Mono' }}
            tickLine={false}
          />
          <YAxis
            domain={[yMin, yMax]}
            tickFormatter={fmtY}
            tick={{ fontSize: 11, fill: 'var(--color-muted)', fontFamily: 'IBM Plex Mono' }}
            tickLine={false}
            axisLine={false}
            width={48}
          />
          <Tooltip content={<CustomTooltip />} />

          {/* Confidence band — upper */}
          <Area
            dataKey="upperVal"
            stroke="none"
            fill="var(--color-primary)"
            fillOpacity={0.12}
            legendType="none"
            isAnimationActive={false}
            name="Upper (95th pct)"
          />
          {/* Confidence band — lower (stacked to create fill between lower and upper) */}
          <Area
            dataKey="lowerVal"
            stroke="none"
            fill="var(--color-bg)"
            fillOpacity={1}
            legendType="none"
            isAnimationActive={false}
            name="Lower (5th pct)"
          />

          {/* Median line */}
          <Line
            type="monotone"
            dataKey="median"
            stroke="var(--color-primary)"
            strokeWidth={2}
            dot={{ r: 4, fill: 'var(--color-primary)', strokeWidth: 0 }}
            activeDot={{ r: 6 }}
            name="Median"
          />

          {/* Scenario reference for 5Y */}
          {hasScenario && (
            <ReferenceLine
              x={forecasts['5y'].label}
              stroke="var(--color-warning)"
              strokeDasharray="4 4"
              label={{ value: 'scenario', position: 'insideTopRight', fontSize: 9, fill: 'var(--color-warning)' }}
            />
          )}

          <Legend
            wrapperStyle={{ fontSize: 11, color: 'var(--color-muted)' }}
            formatter={(value) => value}
          />
        </ComposedChart>
      </ResponsiveContainer>
      <p className="text-xs text-center text-[var(--color-muted)] mt-1 italic">
        GBM analytical 90% confidence band · {ticker} · Not financial advice
      </p>
    </div>
  )
}
