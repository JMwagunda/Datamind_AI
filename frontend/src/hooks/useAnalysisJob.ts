import { useState, useCallback } from 'react'
import { analysisApi } from '../lib/api'
import { useWebSocket } from './useWebSocket'
import type { AnalysisJob, WsEvent } from '../types'

interface UseAnalysisJobReturn {
  job: AnalysisJob | null
  step: string
  progress: number
  reportId: string | null
  error: string | null
  isRunning: boolean
  startAnalysis: (datasetId: string, problemStatement: string) => Promise<void>
  reset: () => void
}

export function useAnalysisJob(): UseAnalysisJobReturn {
  const [job, setJob] = useState<AnalysisJob | null>(null)
  const [step, setStep] = useState('')
  const [progress, setProgress] = useState(0)
  const [reportId, setReportId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const wsUrl = job && ['queued', 'running'].includes(job.status)
    ? analysisApi.wsUrl(job.id)
    : null

  useWebSocket(wsUrl, {
    onMessage: useCallback((event: WsEvent) => {
      if (event.type === 'progress') {
        setStep(event.data.step)
        setProgress(event.data.pct)
      } else if (event.type === 'complete') {
        setProgress(100)
        setStep('Analysis complete!')
        setReportId(event.data.report_id)
        setJob((j) => j ? { ...j, status: 'complete', progress_pct: 100 } : j)
      } else if (event.type === 'error') {
        setError(event.data.message)
        setJob((j) => j ? { ...j, status: 'failed' } : j)
      }
    }, []),
    enabled: !!wsUrl,
  })

  const startAnalysis = async (datasetId: string, problemStatement: string) => {
    setError(null); setProgress(0); setStep('Queuing...'); setReportId(null)
    const newJob = await analysisApi.run(datasetId, problemStatement)
    setJob(newJob)
  }

  const reset = () => {
    setJob(null); setStep(''); setProgress(0); setReportId(null); setError(null)
  }

  return {
    job,
    step,
    progress,
    reportId,
    error,
    isRunning: job?.status === 'queued' || job?.status === 'running',
    startAnalysis,
    reset,
  }
}
