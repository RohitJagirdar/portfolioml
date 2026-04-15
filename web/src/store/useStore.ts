import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { AnalyzeParams, AnalyzeResult } from '@/types/api'

const DEFAULT_PARAMS: AnalyzeParams = {
  budget: 10000,
  num_stocks: 10,
  num_recommendations: 5,
  horizons: ['1m', '6m', '1y', '5y'],
  use_llm_reasons: false,
  viewer_country_code: null,
  viewer_country_source: 'unspecified',
  risk_profile: 'balanced',
  new_names_only: true,
}

interface AppState {
  currentStep: 0 | 1 | 2
  setStep: (step: 0 | 1 | 2) => void
  portfolioFile: File | null
  setPortfolioFile: (file: File | null) => void
  params: AnalyzeParams
  setParams: (params: Partial<AnalyzeParams>) => void
  jobId: string | null
  setJobId: (id: string | null) => void
  result: AnalyzeResult | null
  setResult: (result: AnalyzeResult | null) => void
  theme: 'light' | 'dark'
  toggleTheme: () => void
  selectedTicker: string | null
  setSelectedTicker: (ticker: string | null) => void
  reset: () => void
}

export const useStore = create<AppState>()(
  persist(
    (set) => ({
      currentStep: 0,
      setStep: (step) => set({ currentStep: step }),
      portfolioFile: null,
      setPortfolioFile: (file) => set({ portfolioFile: file }),
      params: DEFAULT_PARAMS,
      setParams: (p) => set((s) => ({ params: { ...s.params, ...p } })),
      jobId: null,
      setJobId: (id) => set({ jobId: id }),
      result: null,
      setResult: (result) => set({ result }),
      theme: 'light',
      toggleTheme: () =>
        set((s) => ({ theme: s.theme === 'light' ? 'dark' : 'light' })),
      selectedTicker: null,
      setSelectedTicker: (ticker) => set({ selectedTicker: ticker }),
      reset: () =>
        set({
          currentStep: 0,
          portfolioFile: null,
          jobId: null,
          result: null,
          selectedTicker: null,
        }),
    }),
    {
      name: 'stock-ml-store',
      partialize: (s) => ({
        theme: s.theme,
        params: {
          viewer_country_code: s.params.viewer_country_code,
          viewer_country_source: s.params.viewer_country_source,
        },
      }),
    }
  )
)
