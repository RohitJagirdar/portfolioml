import { useQuery } from '@tanstack/react-query'
import { getFxRates, getFxCurrencies } from '@/api/client'

export function useFxRates(base: string) {
  return useQuery({
    queryKey: ['fx-rates', base],
    queryFn: () => getFxRates(base),
    staleTime: 60 * 60 * 1000, // 1 hour — matches server-side cache TTL
    refetchInterval: 60 * 60 * 1000,
    retry: 2,
  })
}

export function useFxCurrencies() {
  return useQuery({
    queryKey: ['fx-currencies'],
    queryFn: getFxCurrencies,
    staleTime: Infinity, // currency list never changes between sessions
  })
}
