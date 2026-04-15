import { useEffect } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { submitJob, getJob } from '@/api/client'
import { useStore } from '@/store/useStore'
import type { AnalyzeParams } from '@/types/api'

export function useSubmitAnalysis() {
  const setJobId = useStore((s) => s.setJobId)
  const setStep = useStore((s) => s.setStep)

  return useMutation({
    mutationFn: ({ file, params }: { file: File; params: AnalyzeParams }) =>
      submitJob(file, params),
    onSuccess: (data) => {
      setJobId(data.job_id)
      setStep(2)
    },
  })
}

export function useJobPolling(jobId: string | null) {
  const setResult = useStore((s) => s.setResult)

  const query = useQuery({
    queryKey: ['job', jobId],
    queryFn: () => getJob(jobId!),
    enabled: jobId !== null,
    refetchInterval: (query) => {
      const status = query.state.data?.status
      if (status === 'completed' || status === 'failed') return false
      return 2000
    },
  })

  // Side-effect: store result when job completes
  useEffect(() => {
    const data = query.data
    if (data?.status === 'completed' && data.result) {
      setResult(data.result)
    }
  }, [query.data?.status, query.data?.result, setResult])

  return query
}
