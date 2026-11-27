// Talks to the FastAPI backend. The types mirror api/app/schemas.py.

export type RiskProfile = 'conservative' | 'balanced' | 'aggressive'
export type Action = 'add' | 'hold' | 'trim' | 'sell'

export interface Forecast {
  low: number
  median: number
  high: number
}

export interface Holding {
  ticker: string
  shares: number
  avg_cost: number | null
  price: number | null
  value: number | null
  weight: number | null
  pnl_pct: number | null
  score: number | null
  action: Action | null
}

export interface Pick {
  ticker: string
  score: number
  price: number
  shares: number
  cost: number
  features: Record<string, number>
  forecasts: Record<'1m' | '6m' | '1y', Forecast>
  explanation: string
}

export interface Result {
  as_of: string
  risk_profile: RiskProfile
  budget: number
  invested: number
  cash_left: number
  holdings: Holding[]
  picks: Pick[]
  explained_by: 'template' | 'claude'
  warnings: string[]
  disclaimer: string
}

interface Job {
  id: string
  status: 'running' | 'done' | 'failed'
  progress: number
  step: string
  result: Result | null
  error: string | null
}

export interface Settings {
  budget: number
  numPicks: number
  riskProfile: RiskProfile
  useClaude: boolean
}

// Empty by default: the dev server and nginx both forward /api to the backend.
const API = import.meta.env.VITE_API_URL ?? ''

/** Upload the CSV, then poll the job until it finishes. Calls onProgress along the way. */
export async function analyze(
  file: File,
  settings: Settings,
  onProgress: (percent: number, step: string) => void,
): Promise<Result> {
  const form = new FormData()
  form.append('portfolio', file)
  form.append('budget', String(settings.budget))
  form.append('num_picks', String(settings.numPicks))
  form.append('risk_profile', settings.riskProfile)
  form.append('use_claude', String(settings.useClaude))

  const { job_id } = await request<{ job_id: string }>('/api/analyze', {
    method: 'POST',
    body: form,
  })

  for (;;) {
    const job = await request<Job>(`/api/jobs/${job_id}`)
    onProgress(job.progress, job.step)
    if (job.status === 'done') return job.result!
    if (job.status === 'failed') throw new Error(job.error ?? 'Analysis failed')
    await new Promise((resolve) => setTimeout(resolve, 1000))
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(API + path, init)
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new Error(errorMessage(body) ?? `Request failed (${res.status})`)
  return body as T
}

// FastAPI errors look like {"detail": "message"} or, for validation, {"detail": [{msg}, ...]}.
function errorMessage(body: unknown): string | null {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join('; ')
  return null
}
