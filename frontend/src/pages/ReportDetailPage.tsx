import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeft, Download, Share2, CheckCircle2, ChevronRight, MessageSquare, Send, Loader2 } from 'lucide-react'
import { reportsApi, analysisApi } from '../lib/api'
import { Button, Card, Spinner, Badge } from '../components/ui'
import { formatDistanceToNow } from 'date-fns'
import type { Report } from '../types'

export default function ReportDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [report, setReport] = useState<Report | null>(null)
  const [loading, setLoading] = useState(true)
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [qna, setQna] = useState<Array<{ q: string; a: string }>>([])

  useEffect(() => {
    if (!id) return
    reportsApi.get(id).then(setReport).finally(() => setLoading(false))
  }, [id])

  const handleDownload = async (type: 'pdf' | 'html') => {
    if (!id) return
    const dl = await reportsApi.download(id)
    const url = type === 'pdf' ? dl.pdf_url : dl.html_url
    if (url) window.open(url, '_blank')
  }

  const handleShare = async () => {
    if (!report) return
    await reportsApi.toggleShare(report.id)
    setReport({ ...report, is_shared: !report.is_shared })
  }

  const handleAsk = async () => {
    if (!question.trim() || !report) return
    const q = question.trim(); setQuestion(''); setAsking(true)
    try {
      const { answer } = await analysisApi.followup(report.job_id, q)
      setQna((prev) => [...prev, { q, a: answer }])
    } finally { setAsking(false) }
  }

  if (loading) return <div className="flex items-center justify-center h-full"><Spinner size="lg" /></div>
  if (!report) return <div className="p-8 text-center text-gray-500">Report not found</div>

  const findings = report.findings_json?.findings ?? []
  const recommendations = report.recommendations_json?.recommendations ?? []

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <button onClick={() => navigate('/reports')}
            className="mt-0.5 text-gray-500 hover:text-gray-300 transition-colors">
            <ArrowLeft className="w-5 h-5" />
          </button>
          <div>
            <h1 className="text-lg font-bold text-white line-clamp-2">{report.title}</h1>
            <p className="text-xs text-gray-500 mt-0.5 flex items-center gap-2">
              {formatDistanceToNow(new Date(report.created_at), { addSuffix: true })}
              {report.is_shared && <Badge variant="green">Public</Badge>}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          <Button variant="secondary" size="sm" onClick={handleShare} icon={<Share2 className="w-3.5 h-3.5" />}>
            {report.is_shared ? 'Unshare' : 'Share'}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => handleDownload('html')} icon={<Download className="w-3.5 h-3.5" />}>
            HTML
          </Button>
          <Button size="sm" onClick={() => handleDownload('pdf')} icon={<Download className="w-3.5 h-3.5" />}>
            PDF
          </Button>
        </div>
      </div>

      {/* Executive Summary */}
      {report.executive_summary && (
        <div className="bg-gradient-to-br from-blue-500/8 via-blue-500/4 to-transparent border border-blue-500/20 rounded-2xl p-6">
          <h2 className="text-xs font-bold text-blue-400 uppercase tracking-widest mb-3">Executive Summary</h2>
          <p className="text-sm text-gray-300 leading-relaxed">{report.executive_summary}</p>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Findings */}
        {findings.length > 0 && (
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
              <div className="w-1.5 h-5 bg-blue-400 rounded-full" /> Key Findings
            </h2>
            <ol className="space-y-3">
              {findings.map((f, i) => (
                <li key={i} className="flex gap-3">
                  <span className="w-5 h-5 bg-blue-500/10 border border-blue-500/20 rounded-full flex items-center justify-center text-[10px] font-bold text-blue-400 flex-shrink-0 mt-0.5">
                    {i + 1}
                  </span>
                  <p className="text-sm text-gray-300 leading-relaxed">{f}</p>
                </li>
              ))}
            </ol>
          </Card>
        )}

        {/* Recommendations */}
        {recommendations.length > 0 && (
          <Card className="p-5">
            <h2 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
              <div className="w-1.5 h-5 bg-emerald-400 rounded-full" /> Recommendations
            </h2>
            <ul className="space-y-3">
              {recommendations.map((rec, i) => (
                <li key={i} className="flex gap-3">
                  <ChevronRight className="w-4 h-4 text-emerald-400 flex-shrink-0 mt-0.5" />
                  <p className="text-sm text-gray-300 leading-relaxed">{rec}</p>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>

      {/* Follow-up Q&A */}
      <Card className="overflow-hidden">
        <div className="px-5 py-4 border-b border-gray-800 flex items-center gap-2">
          <MessageSquare className="w-4 h-4 text-purple-400" />
          <h2 className="text-sm font-semibold text-white">Ask a Follow-up Question</h2>
        </div>

        {qna.length > 0 && (
          <div className="divide-y divide-gray-800/60">
            {qna.map(({ q, a }, i) => (
              <div key={i} className="p-5 space-y-3">
                <div className="flex gap-3">
                  <div className="w-6 h-6 bg-purple-500/10 border border-purple-500/20 rounded-full flex items-center justify-center flex-shrink-0 text-xs font-bold text-purple-400">Q</div>
                  <p className="text-sm text-gray-300">{q}</p>
                </div>
                <div className="flex gap-3">
                  <div className="w-6 h-6 bg-blue-500/10 border border-blue-500/20 rounded-full flex items-center justify-center flex-shrink-0">
                    <CheckCircle2 className="w-3 h-3 text-blue-400" />
                  </div>
                  <p className="text-sm text-gray-400 leading-relaxed">{a}</p>
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="p-4 flex gap-3">
          <input value={question} onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleAsk() } }}
            disabled={asking}
            placeholder="Ask anything about this analysis..."
            className="flex-1 bg-gray-800 border border-gray-700 rounded-xl px-3.5 py-2.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500/50 transition-all disabled:opacity-50"
          />
          <Button onClick={handleAsk} loading={asking} disabled={!question.trim()} icon={asking ? undefined : <Send className="w-3.5 h-3.5" />}>
            Ask
          </Button>
        </div>
      </Card>
    </div>
  )
}
