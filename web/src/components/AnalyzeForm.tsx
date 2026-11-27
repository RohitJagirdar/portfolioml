// Step 1: choose a CSV and settings, then hand them to App via onSubmit.

import { useState, type FormEvent } from 'react'
import type { RiskProfile, Settings } from '../api'

const SAMPLE_CSV = `ticker,shares,avg_cost
RELIANCE,20,2450
TCS,10,3600
HDFCBANK,30,1550
INFY,25,1480
ITC,100,410
`

interface Props {
  onSubmit: (file: File, settings: Settings) => void
  error?: string
}

export function AnalyzeForm({ onSubmit, error }: Props) {
  const [file, setFile] = useState<File | null>(null)
  const [budget, setBudget] = useState(100000)
  const [numPicks, setNumPicks] = useState(5)
  const [riskProfile, setRiskProfile] = useState<RiskProfile>('balanced')
  const [useClaude, setUseClaude] = useState(false)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (file) onSubmit(file, { budget, numPicks, riskProfile, useClaude })
  }

  function useSample() {
    setFile(new File([SAMPLE_CSV], 'sample.csv', { type: 'text/csv' }))
  }

  return (
    <form onSubmit={submit} className="card space-y-5">
      <div>
        <label className="label" htmlFor="csv">
          Portfolio CSV
        </label>
        <input
          id="csv"
          type="file"
          accept=".csv,text/csv"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="block w-full text-sm"
        />
        <p className="mt-1 text-sm text-slate-500">
          Columns: <code>ticker,shares,avg_cost</code>. NSE symbols like RELIANCE; add .BO for BSE.{' '}
          <button type="button" onClick={useSample} className="text-blue-600 underline">
            Use a sample portfolio
          </button>
          {file && <span className="ml-2">Selected: {file.name}</span>}
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div>
          <label className="label" htmlFor="budget">
            Cash to invest (₹)
          </label>
          <input
            id="budget"
            type="number"
            min={1}
            className="input"
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value))}
          />
        </div>
        <div>
          <label className="label" htmlFor="picks">
            New stocks to suggest
          </label>
          <input
            id="picks"
            type="number"
            min={1}
            max={20}
            className="input"
            value={numPicks}
            onChange={(e) => setNumPicks(Number(e.target.value))}
          />
        </div>
        <div>
          <label className="label" htmlFor="risk">
            Risk profile
          </label>
          <select
            id="risk"
            className="input"
            value={riskProfile}
            onChange={(e) => setRiskProfile(e.target.value as RiskProfile)}
          >
            <option value="conservative">Conservative</option>
            <option value="balanced">Balanced</option>
            <option value="aggressive">Aggressive</option>
          </select>
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={useClaude}
          onChange={(e) => setUseClaude(e.target.checked)}
        />
        Write explanations with Claude (needs LLM_ENABLED and an API key on the server)
      </label>

      {error && (
        <p
          role="alert"
          className="rounded-lg bg-red-50 p-3 text-sm text-red-700 dark:bg-red-950 dark:text-red-300"
        >
          {error}
        </p>
      )}

      <button type="submit" className="button" disabled={!file || budget <= 0}>
        Analyze
      </button>
    </form>
  )
}
