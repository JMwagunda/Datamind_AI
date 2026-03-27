import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BarChart3, Download, Share2, ArrowRight, Clock, Search } from 'lucide-react'
import { reportsApi } from '../lib/api'
import { Button, Card, Badge, Spinner, EmptyState } from '../components/ui'
import { formatDistanceToNow } from 'date-fns'
import type { Report } from '../types'

export default function ReportsPage() {
  const navigate = useNavigate()
  const [reports, setReports] = useState<Report[]>([])
  const [loading, setLoading] = useState(true)
  const [query, setQuery] = useState('')

  useEffect(() => {
    reportsApi.list(0, 50).then(setReports).finally(() => setLoading(false))
  }, [])

  const filtered = reports.filter((r) =>
    r.title.toLowerCase().includes(query.toLowerCase()) ||
    (r.executive_summary ?? '').toLowerCase().includes(query.toLowerCase())
  )

  const handleDownload = async (e: React.MouseEvent, reportId: string) => {
    e.stopPropagation()
    const dl = await reportsApi.download(reportId)
    if (dl.pdf_url) window.open(dl.pdf_url, '_blank')
    else if (dl.html_url) window.open(dl.html_url, '_blank')
  }

  const handleShare = async (e: React.MouseEvent, reportId: string) => {
    e.stopPropagation()
    await reportsApi.toggleShare(reportId)
    setReports((rs) => rs.map((r) => r.id === reportId ? { ...r, is_shared: !r.is_shared } : r))
  }

  if (loading) return <div className="flex items-center justify-center h-full"><Spinner size="lg" /></div>

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-white">Reports</h1>
          <p className="text-sm text-gray-500 mt-0.5">{reports.length} report{reports.length !== 1 ? 's' : ''} generated</p>
        </div>
      </div>

      {reports.length > 0 && (
        <div className="relative">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-600" />
          <input value={query} onChange={(e) => setQuery(e.target.value)}
            placeholder="Search reports..."
            className="w-full bg-gray-900 border border-gray-800 rounded-xl pl-10 pr-4 py-2.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500/50 transition-all" />
        </div>
      )}

      {filtered.length === 0 ? (
        <EmptyState icon={BarChart3} title={query ? 'No matching reports' : 'No reports yet'}
          description={query ? 'Try a different search term.' : 'Complete an analysis to generate your first report.'} />
      ) : (
        <div className="grid gap-4">
          {filtered.map((r) => (
            <Card key={r.id} onClick={() => navigate(`/reports/${r.id}`)}
              className="p-5 hover:border-gray-700 transition-all group">
              <div className="flex items-start gap-4">
                <div className="w-10 h-10 bg-emerald-500/10 border border-emerald-500/20 rounded-xl flex items-center justify-center flex-shrink-0">
                  <BarChart3 className="w-5 h-5 text-emerald-400" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="text-sm font-semibold text-white group-hover:text-blue-300 transition-colors line-clamp-1">{r.title}</h3>
                    <div className="flex items-center gap-1.5 flex-shrink-0">
                      {r.is_shared && <Badge variant="green">Shared</Badge>}
                    </div>
                  </div>
                  {r.executive_summary && (
                    <p className="text-xs text-gray-500 mt-1 line-clamp-2">{r.executive_summary}</p>
                  )}
                  <div className="flex items-center gap-4 mt-3">
                    <span className="text-xs text-gray-600 flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {formatDistanceToNow(new Date(r.created_at), { addSuffix: true })}
                    </span>
                    <div className="flex items-center gap-1 ml-auto">
                      <button onClick={(e) => handleShare(e, r.id)}
                        className="p-1.5 rounded-lg hover:bg-gray-800 text-gray-600 hover:text-blue-400 transition-all">
                        <Share2 className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={(e) => handleDownload(e, r.id)}
                        className="p-1.5 rounded-lg hover:bg-gray-800 text-gray-600 hover:text-emerald-400 transition-all">
                        <Download className="w-3.5 h-3.5" />
                      </button>
                      <ArrowRight className="w-3.5 h-3.5 text-gray-700 group-hover:text-gray-400 transition-colors ml-1" />
                    </div>
                  </div>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
