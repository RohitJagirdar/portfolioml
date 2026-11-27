import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App'
import type { Result } from './api'
import { inr, pct } from './format'

const result: Result = {
  as_of: '2025-06-30',
  risk_profile: 'balanced',
  budget: 100000,
  invested: 95000,
  cash_left: 5000,
  holdings: [
    {
      ticker: 'TCS',
      shares: 10,
      avg_cost: 3600,
      price: 3900,
      value: 39000,
      weight: 1,
      pnl_pct: 0.083,
      score: -0.2,
      action: 'trim',
    },
  ],
  picks: [
    {
      ticker: 'TRENT',
      score: 0.6,
      price: 5000,
      shares: 19,
      cost: 95000,
      features: { momentum_1m: 0.05, momentum_3m: 0.2 },
      forecasts: {
        '1m': { low: 4500, median: 5050, high: 5600 },
        '6m': { low: 3800, median: 5300, high: 7000 },
        '1y': { low: 3300, median: 5600, high: 8500 },
      },
      explanation: 'TRENT is up 5.0% over the last month.',
    },
  ],
  explained_by: 'template',
  warnings: [],
  disclaimer: 'Not advice.',
}

function mockApi() {
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    const body = url.endsWith('/api/analyze')
      ? { job_id: 'job-1' }
      : { id: 'job-1', status: 'done', progress: 100, step: 'Done', result, error: null }
    return new Response(JSON.stringify(body), { status: 200 })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
})

test('runs an analysis with the sample portfolio and shows the results', async () => {
  const fetchMock = mockApi()
  render(<App />)

  expect(screen.getByRole('button', { name: 'Analyze' })).toBeDisabled()
  fireEvent.click(screen.getByText('Use a sample portfolio'))
  fireEvent.click(screen.getByRole('button', { name: 'Analyze' }))

  expect(await screen.findByText('New stocks to consider')).toBeInTheDocument()
  expect(screen.getByText('TRENT is up 5.0% over the last month.')).toBeInTheDocument()
  expect(screen.getByText('trim')).toBeInTheDocument()

  const form = fetchMock.mock.calls[0][1]?.body as FormData
  expect(form.get('budget')).toBe('100000')
  expect(form.get('risk_profile')).toBe('balanced')
})

test('shows the server error message when the upload is rejected', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(
      async () =>
        new Response(JSON.stringify({ detail: 'CSV must have columns' }), { status: 400 }),
    ),
  )
  render(<App />)
  fireEvent.click(screen.getByText('Use a sample portfolio'))
  fireEvent.click(screen.getByRole('button', { name: 'Analyze' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('CSV must have columns')
})

test('formats rupees in Indian style', () => {
  expect(inr(123456)).toBe('₹1,23,456')
  expect(pct(0.123)).toBe('+12.3%')
  expect(pct(null)).toBe('—')
})
