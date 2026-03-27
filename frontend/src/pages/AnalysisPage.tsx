import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { Brain, Database, BarChart3, FileText, CheckCircle2, XCircle, Loader2, ChevronRight } from 'lucide-react'
import { analysisApi } from '../lib/api'
import { useWebSocket } from '../hooks/useWebSocket'
import { Button, Card, ProgressBar } from '../components/ui'
import type { AnalysisJob, WsEvent } from '../types'
import clsx from 'clsx'

const STEPS = [
  { label: 'Profiling',  icon: Database,  threshold: 35 },
  { label: 'Analyzing',  icon: Brain,     threshold: 70 },
  { label: 'Reporting',  icon: BarChart3, threshold: 100 },
]

export default function AnalysisPage() {
  const { jobId } = useParams<{ jobId: string }>()
  const navigate = useNavigate()

  const [job, setJob]           = useState<AnalysisJob | null>(null)
  const [step, setStep]         = useState('Initializing...')
  const [progress, setProgress] = useState(0)
  const [reportId, setReportId] = useState<string | null>(null)
  const [error, setError]       = useState<string | null>(null)
  const [logLines, setLogLines] = useState<string[]>([])

  const isRunning = !reportId && !error

  // Poll status on mount
  useEffect(() => {
    if (!jobId) return
    analysisApi.status(jobId).then((j) => {
      setJob(j)
      setProgress(j.progress_pct)
      if (j.current_step) setStep(j.current_step)
      if (j.status === 'complete') {
        setProgress(100); setStep('Analysis complete!')
      }
      if (j.status === 'failed') setError(j.error_message || 'Analysis failed')
    }).catch(() => setError('Could not load job status'))
  }, [jobId])

  // Live WebSocket
  const wsUrl = jobId && isRunning ? analysisApi.wsUrl(jobId) : null
  useWebSocket(wsUrl, {
    onMessage: (event: WsEvent) => {
      if (event.type === 'progress') {
        setStep(event.data.step)
        setProgress(event.data.pct)
        setLogLines((prev) => [...prev.slice(-20), `[${new Date().toLocaleTimeString()}] ${event.data.step}`])
      } else if (event.type === 'complete') {
        setProgress(100)
        setStep('Analysis complete!')
        setReportId(event.data.report_id)
      } else if (event.type === 'error') {
        setError(event.data.message)
      }
    },
    enabled: !!wsUrl,
  })

  const activeStepIdx = STEPS.findIndex((s) => progress < s.threshold)
  const active = activeStepIdx === -1 ? STEPS.length : activeStepIdx

  return (
    <div className="p-6 max-w-2xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-bold text-white">Analysis in Progress</h1>
        <p className="text-sm text-gray-500 mt-0.5">
          {job?.problem_statement ?? 'DataMind agents are working on your dataset...'}
        </p>
      </div>

      {/* Main status card */}
      <Card className="p-6 text-center space-y-5">
        {/* Animated icon */}
        <div className="flex justify-center">
          <div className="relative w-20 h-20">
            <div className={clsx(
              'w-20 h-20 rounded-2xl flex items-center justify-center',
              error   ? 'bg-red-500/10 border border-red-500/20' :
              reportId ? 'bg-emerald-500/10 border border-emerald-500/20' :
                         'bg-blue-500/10 border border-blue-500/20'
            )}>
              {error    ? <XCircle    className="w-9 h-9 text-red-400" /> :
               reportId ? <CheckCircle2 className="w-9 h-9 text-emerald-400" /> :
                          <Brain className="w-9 h-9 text-blue-400 animate-pulse" />}
            </div>
            {!error && !reportId && (
              <div className="absolute inset-0 rounded-2xl border-2 border-blue-400 border-t-transparent animate-spin" />
            )}
          </div>
        </div>

        <div>
          <p className={clsx('text-base font-semibold',
            error ? 'text-red-400' : reportId ? 'text-emerald-400' : 'text-white')}>
            {error ?? step}
          </p>
          <p className="text-xs text-gray-600 mt-1">Job ID: {jobId}</p>
        </div>

        {!error && <ProgressBar value={progress} sublabel={`${progress}%`} />}

        {/* Step pipeline */}
        <div className="flex items-center justify-center gap-1">
          {STEPS.map((s, i) => {
            const Icon = s.icon
            const done   = progress >= s.threshold
            const current = i === active && !reportId && !error
            return (
              <div key={s.label} className="flex items-center gap-1">
                {i > 0 && <ChevronRight className="w-3 h-3 text-gray-700" />}
                <div className={clsx(
                  'flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium transition-all',
                  done    ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' :
                  current ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20' :
                             'bg-gray-800 text-gray-600 border border-gray-700'
                )}>
                  {current ? <Loader2 className="w-3 h-3 animate-spin" /> : <Icon className="w-3 h-3" />}
                  {s.label}
                </div>
              </div>
            )
          })}
        </div>
      </Card>

      {/* Log stream */}
      {logLines.length > 0 && (
        <Card className="overflow-hidden">
          <div className="px-4 py-3 border-b border-gray-800">
            <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Agent Log</p>
          </div>
          <div className="p-4 font-mono text-xs text-gray-500 space-y-1 max-h-40 overflow-y-auto">
            {logLines.map((l, i) => (
              <div key={i} className="flex gap-2">
                <span className="text-gray-700 flex-shrink-0">›</span>
                <span>{l}</span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Actions */}
      {reportId && (
        <Button size="lg" className="w-full" onClick={() => navigate(`/reports/${reportId}`)}
          icon={<FileText className="w-4 h-4" />}>
          View Report
        </Button>
      )}
      {error && (
        <Button variant="secondary" size="lg" className="w-full" onClick={() => navigate('/upload')}>
          Try Again
        </Button>
      )}
    </div>
  )
}
