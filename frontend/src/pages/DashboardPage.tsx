import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Upload, BarChart3, FlaskConical, Database, ArrowRight, Clock, CheckCircle2, XCircle } from 'lucide-react'
import { datasetsApi, reportsApi, analysisApi } from '../lib/api'
import { useAuthStore } from '../store/authStore'
import { StatCard, Card, Badge, Button, Spinner, EmptyState } from '../components/ui'
import { formatDistanceToNow } from 'date-fns'
import type { Dataset, Report } from '../types'

export default function DashboardPage() {
  const { user } = useAuthStore()
  const navigate = useNavigate()
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [reports, setReports] = useState<Report[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([datasetsApi.list(0, 5), reportsApi.list(0, 5)])
      .then(([d, r]) => { setDatasets(d.datasets); setReports(r) })
      .finally(() => setLoading(false))
  }, [])

  const statusBadge = (s: string) => {
    const map: Record<string, 'green' | 'blue' | 'amber' | 'red' | 'gray'> = {
      ready: 'green', pending: 'amber', profiling: 'blue', error: 'red', complete: 'green', failed: 'red', running: 'blue', queued: 'gray',
    }
    return <Badge variant={map[s] ?? 'gray'}>{s}</Badge>
  }

  const greeting = () => {
    const h = new Date().getHours()
    return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'
  }

  if (loading) return (
    <div className="flex items-center justify-center h-full">
      <Spinner size="lg" />
    </div>
  )

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-7">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-xl font-bold text-white">{greeting()}, {user?.full_name?.split(' ')[0]} 👋</h1>
          <p className="text-sm text-gray-500 mt-0.5">Here's what's happening with your data</p>
        </div>
        <Button onClick={() => navigate('/upload')} icon={<Upload className="w-4 h-4" />}>
          New Analysis
        </Button>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Total Datasets" value={datasets.length} icon={Database} color="blue" />
        <StatCard label="Reports Generated" value={reports.length} icon={BarChart3} color="green" />
        <StatCard label="Active Jobs" value={0} icon={FlaskConical} color="amber" />
        <StatCard label="Analyses Run" value={reports.length} icon={CheckCircle2} color="purple" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Datasets */}
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Database className="w-4 h-4 text-blue-400" /> Recent Datasets
            </h2>
            <button onClick={() => navigate('/upload')} className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1 transition-colors">
              Upload <ArrowRight className="w-3 h-3" />
            </button>
          </div>
          {datasets.length === 0 ? (
            <EmptyState icon={Database} title="No datasets yet" description="Upload your first dataset to get started."
              action={<Button size="sm" onClick={() => navigate('/upload')} icon={<Upload className="w-3.5 h-3.5" />}>Upload Dataset</Button>} />
          ) : (
            <ul className="divide-y divide-gray-800/60">
              {datasets.map((d) => (
                <li key={d.id} onClick={() => navigate('/upload', { state: { datasetId: d.id } })}
                  className="flex items-center justify-between px-5 py-3.5 hover:bg-gray-800/40 cursor-pointer transition-colors group">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-8 h-8 bg-blue-500/10 border border-blue-500/20 rounded-lg flex items-center justify-center flex-shrink-0">
                      <span className="text-[10px] font-bold text-blue-400 uppercase">{d.file_extension}</span>
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-gray-200 truncate">{d.name}</p>
                      <p className="text-xs text-gray-600">
                        {d.row_count ? `${d.row_count.toLocaleString()} rows` : '—'} · {(d.file_size_bytes / 1024).toFixed(0)}KB
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 flex-shrink-0">
                    {statusBadge(d.status)}
                    <ArrowRight className="w-3.5 h-3.5 text-gray-700 group-hover:text-gray-400 transition-colors" />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* Recent Reports */}
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-emerald-400" /> Recent Reports
            </h2>
            <button onClick={() => navigate('/reports')} className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1 transition-colors">
              View all <ArrowRight className="w-3 h-3" />
            </button>
          </div>
          {reports.length === 0 ? (
            <EmptyState icon={BarChart3} title="No reports yet" description="Run your first analysis to generate a report." />
          ) : (
            <ul className="divide-y divide-gray-800/60">
              {reports.map((r) => (
                <li key={r.id} onClick={() => navigate(`/reports/${r.id}`)}
                  className="flex items-center gap-3 px-5 py-3.5 hover:bg-gray-800/40 cursor-pointer transition-colors group">
                  <div className="w-8 h-8 bg-emerald-500/10 border border-emerald-500/20 rounded-lg flex items-center justify-center flex-shrink-0">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-gray-200 truncate">{r.title}</p>
                    <p className="text-xs text-gray-600 flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {formatDistanceToNow(new Date(r.created_at), { addSuffix: true })}
                    </p>
                  </div>
                  <ArrowRight className="w-3.5 h-3.5 text-gray-700 group-hover:text-gray-400 flex-shrink-0 transition-colors" />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {/* Quick-start CTA */}
      {datasets.length === 0 && (
        <div className="relative bg-gradient-to-br from-blue-500/10 via-blue-500/5 to-transparent border border-blue-500/20 rounded-2xl p-7 overflow-hidden">
          <div className="absolute top-0 right-0 w-64 h-64 bg-blue-500/5 rounded-full blur-3xl -translate-y-1/2 translate-x-1/2 pointer-events-none" />
          <h3 className="text-base font-bold text-white mb-1">Start your first analysis</h3>
          <p className="text-sm text-gray-400 mb-4 max-w-md">
            Upload a CSV, Excel, or JSON file and describe what you want to know.
            DataMind's AI agents will profile your data, run analysis, and generate a full report — entirely locally.
          </p>
          <Button onClick={() => navigate('/upload')} icon={<Upload className="w-4 h-4" />} size="lg">
            Upload Dataset
          </Button>
        </div>
      )}
    </div>
  )
}
