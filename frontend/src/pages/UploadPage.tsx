import { useState, useCallback } from 'react'
import { useDropzone } from 'react-dropzone'
import { useNavigate, useLocation } from 'react-router-dom'
import { Upload, FileText, X, ChevronRight, Sparkles, AlertCircle, CheckCircle2, Loader2 } from 'lucide-react'
import { datasetsApi } from '../lib/api'
import { useAnalysisJob } from '../hooks/useAnalysisJob'
import { Button, Card, ProgressBar } from '../components/ui'
import clsx from 'clsx'
import type { Dataset } from '../types'

const SUGGESTIONS = [
  'Identify the top-performing segments and what drives their success',
  'Find anomalies and outliers that need immediate attention',
  'Compare performance across categories and identify trends',
  'Predict which factors most influence the target outcome',
  'Summarize key insights and recommend next actions',
]

const ACCEPTED = { 'text/csv': ['.csv'], 'application/json': ['.json'],
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
  'application/vnd.ms-excel': ['.xls'], 'application/octet-stream': ['.parquet'] }

export default function UploadPage() {
  const navigate = useNavigate()
  const [file, setFile] = useState<File | null>(null)
  const [datasetName, setDatasetName] = useState('')
  const [uploadedDataset, setUploadedDataset] = useState<Dataset | null>(null)
  const [problemStatement, setProblemStatement] = useState('')
  const [uploadProgress, setUploadProgress] = useState(0)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const { startAnalysis, isRunning, step, progress, reportId, error: jobError, job } = useAnalysisJob()

  // Navigate to report when done
  if (reportId) {
    navigate(`/reports/${reportId}`)
  }

  const onDrop = useCallback((accepted: File[]) => {
    const f = accepted[0]
    if (!f) return
    setFile(f)
    setDatasetName(f.name.replace(/\.[^.]+$/, '').replace(/[-_]/g, ' '))
    setUploadError('')
    setUploadedDataset(null)
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop, accept: ACCEPTED, maxFiles: 1,
    maxSize: 500 * 1024 * 1024,
    onDropRejected: (r) => setUploadError(r[0]?.errors[0]?.message || 'File rejected'),
  })

  const handleUpload = async () => {
    if (!file) return
    setUploading(true); setUploadError('')
    try {
      const dataset = await datasetsApi.upload(file, datasetName || file.name, setUploadProgress)
      setUploadedDataset(dataset)
    } catch (e: any) {
      setUploadError(e?.response?.data?.detail || 'Upload failed')
    } finally { setUploading(false) }
  }

  const handleAnalyze = async () => {
    if (!uploadedDataset || !problemStatement.trim()) return
    try { await startAnalysis(uploadedDataset.id, problemStatement) }
    catch (e: any) { /* error shown via jobError */ }
  }

  const fmt = (b: number) => b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${(b / 1024).toFixed(0)} KB`

  return (
    <div className="p-6 max-w-3xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-xl font-bold text-white">New Analysis</h1>
        <p className="text-sm text-gray-500 mt-0.5">Upload a dataset and describe what you want to discover</p>
      </div>

      {/* Step indicators */}
      <div className="flex items-center gap-2 text-xs">
        {['Upload Dataset', 'Define Problem', 'Run Analysis'].map((s, i) => {
          const done = i === 0 ? !!uploadedDataset : i === 1 ? !!problemStatement && !!uploadedDataset : isRunning || !!reportId
          const active = i === 0 ? !uploadedDataset : i === 1 ? !!uploadedDataset && !isRunning : isRunning
          return (
            <div key={s} className="flex items-center gap-2">
              {i > 0 && <ChevronRight className="w-3 h-3 text-gray-700 flex-shrink-0" />}
              <span className={clsx('font-medium', done ? 'text-emerald-400' : active ? 'text-blue-400' : 'text-gray-600')}>
                {done && <CheckCircle2 className="w-3 h-3 inline mr-1" />}{s}
              </span>
            </div>
          )
        })}
      </div>

      {/* Step 1: Upload */}
      {!uploadedDataset ? (
        <Card className="overflow-hidden">
          <div className="px-5 py-4 border-b border-gray-800">
            <h2 className="text-sm font-semibold text-white">Step 1 — Upload Dataset</h2>
          </div>
          <div className="p-5 space-y-4">
            <div {...getRootProps()} className={clsx(
              'border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-all duration-200',
              isDragActive ? 'border-blue-400 bg-blue-500/5' : file ? 'border-emerald-500/50 bg-emerald-500/5' : 'border-gray-700 hover:border-gray-600 hover:bg-gray-800/30'
            )}>
              <input {...getInputProps()} />
              {file ? (
                <div className="flex flex-col items-center gap-3">
                  <div className="w-12 h-12 bg-emerald-500/10 border border-emerald-500/20 rounded-xl flex items-center justify-center">
                    <FileText className="w-6 h-6 text-emerald-400" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-emerald-400">{file.name}</p>
                    <p className="text-xs text-gray-500 mt-0.5">{fmt(file.size)}</p>
                  </div>
                  <button onClick={(e) => { e.stopPropagation(); setFile(null); setDatasetName('') }}
                    className="text-xs text-gray-500 hover:text-gray-300 flex items-center gap-1 transition-colors">
                    <X className="w-3 h-3" /> Remove
                  </button>
                </div>
              ) : (
                <div className="flex flex-col items-center gap-3">
                  <div className="w-12 h-12 bg-gray-800 border border-gray-700 rounded-xl flex items-center justify-center">
                    <Upload className="w-6 h-6 text-gray-500" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-gray-300">
                      {isDragActive ? 'Drop it here' : 'Drag & drop your file'}
                    </p>
                    <p className="text-xs text-gray-600 mt-0.5">or click to browse · CSV, Excel, JSON, Parquet · max 500MB</p>
                  </div>
                </div>
              )}
            </div>

            {uploadError && (
              <div className="flex items-center gap-2 bg-red-500/10 border border-red-500/20 text-red-400 text-sm px-3 py-2.5 rounded-lg">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />{uploadError}
              </div>
            )}

            {file && (
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1.5">Dataset name</label>
                <input value={datasetName} onChange={(e) => setDatasetName(e.target.value)}
                  className="w-full bg-gray-800 border border-gray-700 rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500/50 transition-all"
                  placeholder="Give your dataset a descriptive name" />
              </div>
            )}

            {uploading && <ProgressBar value={uploadProgress} label="Uploading..." sublabel={`${uploadProgress}%`} />}

            {file && (
              <Button onClick={handleUpload} loading={uploading} disabled={!datasetName.trim()} size="lg" className="w-full">
                {uploading ? 'Uploading...' : 'Upload Dataset'}
              </Button>
            )}
          </div>
        </Card>
      ) : (
        /* Step 2 & 3: Analyze */
        <div className="space-y-5">
          {/* Uploaded summary */}
          <div className="flex items-center gap-3 bg-emerald-500/5 border border-emerald-500/20 rounded-xl px-4 py-3">
            <CheckCircle2 className="w-5 h-5 text-emerald-400 flex-shrink-0" />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-emerald-400">{uploadedDataset.name}</p>
              <p className="text-xs text-gray-500">{fmt(uploadedDataset.file_size_bytes)} · {uploadedDataset.file_extension.toUpperCase()}</p>
            </div>
            {!isRunning && (
              <button onClick={() => setUploadedDataset(null)} className="text-gray-600 hover:text-gray-400 transition-colors">
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          <Card className="overflow-hidden">
            <div className="px-5 py-4 border-b border-gray-800">
              <h2 className="text-sm font-semibold text-white">Step 2 — Define Your Problem</h2>
            </div>
            <div className="p-5 space-y-4">
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1.5">What do you want to know?</label>
                <textarea
                  rows={3}
                  value={problemStatement}
                  onChange={(e) => setProblemStatement(e.target.value)}
                  disabled={isRunning}
                  placeholder="Describe your analytical goal in plain English..."
                  className="w-full bg-gray-800 border border-gray-700 rounded-xl px-3.5 py-2.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500/50 resize-none transition-all disabled:opacity-50"
                />
              </div>

              {/* Suggestion chips */}
              {!isRunning && (
                <div>
                  <p className="text-xs text-gray-600 mb-2">Suggestions:</p>
                  <div className="flex flex-wrap gap-2">
                    {SUGGESTIONS.map((s) => (
                      <button key={s} onClick={() => setProblemStatement(s)}
                        className="text-xs px-2.5 py-1.5 bg-gray-800 border border-gray-700 hover:border-blue-500/40 hover:bg-blue-500/5 hover:text-blue-400 text-gray-400 rounded-lg transition-all duration-150 text-left">
                        <Sparkles className="w-2.5 h-2.5 inline mr-1 text-yellow-500" />{s}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </Card>

          {/* Progress */}
          {isRunning && (
            <Card className="p-5 space-y-4">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 bg-blue-500/10 border border-blue-500/20 rounded-xl flex items-center justify-center flex-shrink-0">
                  <Loader2 className="w-4.5 h-4.5 text-blue-400 animate-spin" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-white">Analysis in progress</p>
                  <p className="text-xs text-gray-500">{step || 'Initializing agents...'}</p>
                </div>
                <span className="ml-auto text-xl font-bold text-blue-400">{progress}%</span>
              </div>
              <ProgressBar value={progress} animated />
              <div className="grid grid-cols-3 gap-2">
                {[
                  { label: 'Profiling', done: progress >= 35 },
                  { label: 'Analyzing', done: progress >= 70 },
                  { label: 'Reporting', done: progress >= 100 },
                ].map(({ label, done }) => (
                  <div key={label} className={clsx('text-center text-xs py-1.5 rounded-lg border transition-all',
                    done ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400' : 'bg-gray-800 border-gray-700 text-gray-600')}>
                    {done ? '✓' : '○'} {label}
                  </div>
                ))}
              </div>
            </Card>
          )}

          {(jobError) && (
            <div className="flex items-center gap-2 bg-red-500/10 border border-red-500/20 text-red-400 text-sm px-4 py-3 rounded-xl">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />{jobError}
            </div>
          )}

          {!isRunning && (
            <Button
              onClick={handleAnalyze}
              disabled={!problemStatement.trim()}
              size="lg"
              className="w-full"
              icon={<Sparkles className="w-4 h-4" />}
            >
              Run Analysis
            </Button>
          )}
        </div>
      )}
    </div>
  )
}
