// The app has three screens: the form, a progress bar while the analysis runs, and the results.
//
//   AnalyzeForm --submit--> analyze() in api.ts --polls job--> Results
//                                 |
//                           ProgressBar (while running)

import { useState } from 'react'
import { analyze, type Result, type Settings } from './api'
import { AnalyzeForm } from './components/AnalyzeForm'
import { ProgressBar } from './components/ProgressBar'
import { Results } from './components/Results'

type Screen =
  | { name: 'form'; error?: string }
  | { name: 'running'; percent: number; step: string }
  | { name: 'results'; result: Result }

export default function App() {
  const [screen, setScreen] = useState<Screen>({ name: 'form' })

  async function run(file: File, settings: Settings) {
    setScreen({ name: 'running', percent: 0, step: 'Uploading' })
    try {
      const result = await analyze(file, settings, (percent, step) =>
        setScreen({ name: 'running', percent, step }),
      )
      setScreen({ name: 'results', result })
    } catch (err) {
      setScreen({ name: 'form', error: (err as Error).message })
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <header className="mb-8">
        <h1 className="text-2xl font-bold">PortfolioML</h1>
        <p className="text-slate-500">
          Score your NSE/BSE holdings and find new ideas from the NIFTY 100. Educational project,
          not investment advice.
        </p>
      </header>

      {screen.name === 'form' && <AnalyzeForm onSubmit={run} error={screen.error} />}
      {screen.name === 'running' && <ProgressBar percent={screen.percent} step={screen.step} />}
      {screen.name === 'results' && (
        <Results result={screen.result} onStartOver={() => setScreen({ name: 'form' })} />
      )}
    </div>
  )
}
