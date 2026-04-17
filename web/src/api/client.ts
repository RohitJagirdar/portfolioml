import type { JobRecord, ApiError, AnalyzeParams, FxRatesResponse, CurrencyMeta } from '@/types/api'

const BASE = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000') + '/api/v1'

export class ApiException extends Error {
  constructor(public readonly apiError: ApiError) {
    super(apiError.message)
    this.name = 'ApiException'
  }
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({
      error: { code: 'UNKNOWN', message: res.statusText, details: [] },
    }))
    throw new ApiException(
      body.error ?? { code: String(res.status), message: res.statusText, details: [] }
    )
  }
  return res.json() as Promise<T>
}

export async function submitJob(
  file: File,
  params: AnalyzeParams
): Promise<{ job_id: string; status: string }> {
  const form = new FormData()
  form.append('portfolio', file)
  form.append('budget', String(params.budget))
  form.append('num_stocks', String(params.num_stocks))
  form.append('num_recommendations', String(params.num_recommendations))
  form.append('horizons', params.horizons.join(','))
  form.append('use_llm_reasons', String(params.use_llm_reasons))
  form.append('viewer_country_code', params.viewer_country_code ?? '')
  form.append('viewer_country_source', params.viewer_country_source)
  form.append('risk_profile', params.risk_profile)
  form.append('new_names_only', String(params.new_names_only))

  const res = await fetch(`${BASE}/analyze`, { method: 'POST', body: form })
  return handleResponse<{ job_id: string; status: string }>(res)
}

export async function getJob(jobId: string): Promise<JobRecord> {
  const res = await fetch(`${BASE}/jobs/${jobId}`)
  return handleResponse<JobRecord>(res)
}

export async function getFxRates(base: string): Promise<FxRatesResponse> {
  const res = await fetch(`${BASE}/fx/rates?base=${encodeURIComponent(base)}`)
  return handleResponse<FxRatesResponse>(res)
}

export async function getFxCurrencies(): Promise<{ currencies: Record<string, CurrencyMeta> }> {
  const res = await fetch(`${BASE}/fx/currencies`)
  return handleResponse<{ currencies: Record<string, CurrencyMeta> }>(res)
}
