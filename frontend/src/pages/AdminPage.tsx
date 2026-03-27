import { useEffect, useState } from 'react'
import { Shield, Users, ScrollText, UserPlus, CheckCircle2, XCircle, Activity, Server } from 'lucide-react'
import { adminApi } from '../lib/api'
import { Card, Button, Badge, Modal, Spinner, EmptyState } from '../components/ui'
import { formatDistanceToNow } from 'date-fns'
import clsx from 'clsx'
import type { User, AuditLog, HealthResponse } from '../types'

type Tab = 'users' | 'logs' | 'health'

const FIELD = (label: string, props: React.InputHTMLAttributes<HTMLInputElement>) => (
  <div>
    <label className="block text-xs font-medium text-gray-400 mb-1.5">{label}</label>
    <input {...props}
      className="w-full bg-gray-800 border border-gray-700 rounded-xl px-3.5 py-2.5 text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500/50 transition-all" />
  </div>
)

export default function AdminPage() {
  const [tab, setTab] = useState<Tab>('users')
  const [users, setUsers]   = useState<User[]>([])
  const [logs, setLogs]     = useState<AuditLog[]>([])
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({ email: '', full_name: '', password: '', role: 'analyst' })
  const [creating, setCreating] = useState(false)
  const [toast, setToast] = useState<{ msg: string; ok: boolean } | null>(null)

  const showToast = (msg: string, ok = true) => {
    setToast({ msg, ok })
    setTimeout(() => setToast(null), 3000)
  }

  useEffect(() => {
    Promise.all([adminApi.users(), adminApi.health()])
      .then(([u, h]) => { setUsers(u.users); setHealth(h) })
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    if (tab === 'logs' && logs.length === 0) {
      adminApi.auditLogs().then(setLogs).catch(() => {})
    }
  }, [tab])

  const handleCreate = async () => {
    if (!form.email || !form.full_name || !form.password) return
    setCreating(true)
    try {
      const user = await adminApi.createUser(form)
      setUsers((u) => [user, ...u])
      setShowCreate(false)
      setForm({ email: '', full_name: '', password: '', role: 'analyst' })
      showToast('User created successfully')
    } catch (e: any) {
      showToast(e?.response?.data?.detail || 'Failed to create user', false)
    } finally { setCreating(false) }
  }

  const handleDeactivate = async (id: string) => {
    if (!confirm('Deactivate this user?')) return
    await adminApi.deactivateUser(id)
    setUsers((u) => u.map((x) => x.id === id ? { ...x, is_active: false } : x))
    showToast('User deactivated')
  }

  const roleColor = (role: string): 'purple' | 'blue' | 'gray' | 'amber' =>
    ({ admin: 'purple', analyst: 'blue', viewer: 'gray', api_user: 'amber' } as any)[role] ?? 'gray'

  const actionColor = (action: string) =>
    action.includes('fail') || action.includes('delete') ? 'text-red-400' :
    action.includes('login') ? 'text-blue-400' :
    action.includes('creat') || action.includes('upload') ? 'text-emerald-400' : 'text-gray-400'

  if (loading) return <div className="flex items-center justify-center h-full"><Spinner size="lg" /></div>

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      {/* Toast */}
      {toast && (
        <div className={clsx(
          'fixed top-4 right-4 z-50 flex items-center gap-2 px-4 py-3 rounded-xl border text-sm font-medium shadow-xl',
          toast.ok
            ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400'
            : 'bg-red-500/10 border-red-500/20 text-red-400'
        )}>
          {toast.ok ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
          {toast.msg}
        </div>
      )}

      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 bg-purple-500/10 border border-purple-500/20 rounded-xl flex items-center justify-center">
            <Shield className="w-4.5 h-4.5 text-purple-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Admin Panel</h1>
            <p className="text-sm text-gray-500">{users.length} users · {logs.length} log entries</p>
          </div>
        </div>
        {tab === 'users' && (
          <Button onClick={() => setShowCreate(true)} icon={<UserPlus className="w-4 h-4" />}>Add User</Button>
        )}
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-gray-900 border border-gray-800 p-1 rounded-xl w-fit">
        {([['users', Users, 'Users'], ['logs', ScrollText, 'Audit Logs'], ['health', Activity, 'System Health']] as const).map(([key, Icon, label]) => (
          <button key={key} onClick={() => setTab(key)}
            className={clsx('flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all',
              tab === key ? 'bg-gray-800 text-white' : 'text-gray-500 hover:text-gray-300')}>
            <Icon className="w-3.5 h-3.5" />{label}
          </button>
        ))}
      </div>

      {/* Users tab */}
      {tab === 'users' && (
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-800">
                {['User', 'Role', 'Status', 'Last Login', ''].map((h) => (
                  <th key={h} className="px-5 py-3.5 text-left text-xs font-semibold text-gray-500 uppercase tracking-wide">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/60">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-gray-800/30 transition-colors">
                  <td className="px-5 py-3.5">
                    <div className="flex items-center gap-3">
                      <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center text-[10px] font-bold text-white flex-shrink-0">
                        {u.full_name[0]?.toUpperCase()}
                      </div>
                      <div>
                        <p className="font-medium text-gray-200">{u.full_name}</p>
                        <p className="text-xs text-gray-600">{u.email}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-3.5"><Badge variant={roleColor(u.role)}>{u.role}</Badge></td>
                  <td className="px-5 py-3.5">
                    <Badge variant={u.is_active ? 'green' : 'red'}>{u.is_active ? 'Active' : 'Inactive'}</Badge>
                  </td>
                  <td className="px-5 py-3.5 text-xs text-gray-500">
                    {u.last_login_at ? formatDistanceToNow(new Date(u.last_login_at), { addSuffix: true }) : 'Never'}
                  </td>
                  <td className="px-5 py-3.5 text-right">
                    {u.is_active && (
                      <button onClick={() => handleDeactivate(u.id)}
                        className="text-xs text-gray-600 hover:text-red-400 transition-colors">Deactivate</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {/* Logs tab */}
      {tab === 'logs' && (
        <Card className="overflow-hidden">
          {logs.length === 0 ? (
            <EmptyState icon={ScrollText} title="No audit logs" description="Actions will appear here as users interact with the system." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-800">
                    {['Time', 'User', 'Action', 'Resource', 'IP', 'Result'].map((h) => (
                      <th key={h} className="px-4 py-3.5 text-left text-xs font-semibold text-gray-500 uppercase tracking-wide whitespace-nowrap">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-800/60">
                  {logs.map((l) => (
                    <tr key={l.id} className="hover:bg-gray-800/30 transition-colors">
                      <td className="px-4 py-3 text-xs text-gray-600 whitespace-nowrap">
                        {formatDistanceToNow(new Date(l.created_at), { addSuffix: true })}
                      </td>
                      <td className="px-4 py-3 text-xs text-gray-400 max-w-[140px] truncate">{l.user_email ?? '—'}</td>
                      <td className="px-4 py-3">
                        <span className={clsx('text-xs font-mono font-medium', actionColor(l.action))}>{l.action}</span>
                      </td>
                      <td className="px-4 py-3 text-xs text-gray-600">{l.resource_type ?? '—'}</td>
                      <td className="px-4 py-3 text-xs text-gray-700 font-mono">{l.ip_address ?? '—'}</td>
                      <td className="px-4 py-3">
                        {l.success
                          ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                          : <XCircle className="w-3.5 h-3.5 text-red-500" />}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {/* Health tab */}
      {tab === 'health' && health && (
        <div className="space-y-4">
          <div className={clsx(
            'flex items-center gap-3 px-5 py-4 rounded-2xl border',
            health.status === 'ok'
              ? 'bg-emerald-500/5 border-emerald-500/20'
              : 'bg-amber-500/5 border-amber-500/20'
          )}>
            <div className={clsx('w-3 h-3 rounded-full', health.status === 'ok' ? 'bg-emerald-400' : 'bg-amber-400')} />
            <div>
              <p className={clsx('font-semibold text-sm', health.status === 'ok' ? 'text-emerald-400' : 'text-amber-400')}>
                System {health.status === 'ok' ? 'Operational' : 'Degraded'}
              </p>
              <p className="text-xs text-gray-500">v{health.version} · {health.environment}</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {health.services.map((s) => (
              <Card key={s.name} className="p-4">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <Server className="w-4 h-4 text-gray-600" />
                    <span className="text-sm font-semibold text-gray-300 capitalize">{s.name}</span>
                  </div>
                  <div className={clsx('w-2 h-2 rounded-full',
                    s.status === 'ok' ? 'bg-emerald-400' : s.status === 'degraded' ? 'bg-amber-400' : 'bg-red-400')} />
                </div>
                <Badge variant={s.status === 'ok' ? 'green' : s.status === 'degraded' ? 'amber' : 'red'}>
                  {s.status}
                </Badge>
                {s.detail && <p className="text-xs text-gray-600 mt-2 line-clamp-2">{s.detail}</p>}
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Create user modal */}
      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create New User">
        <div className="space-y-4">
          {FIELD('Full Name', { placeholder: 'Jane Smith', value: form.full_name, onChange: (e) => setForm({ ...form, full_name: e.target.value }) })}
          {FIELD('Email Address', { type: 'email', placeholder: 'jane@company.com', value: form.email, onChange: (e) => setForm({ ...form, email: e.target.value }) })}
          {FIELD('Password', { type: 'password', placeholder: 'Min 8 chars, 1 uppercase, 1 number', value: form.password, onChange: (e) => setForm({ ...form, password: e.target.value }) })}
          <div>
            <label className="block text-xs font-medium text-gray-400 mb-1.5">Role</label>
            <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}
              className="w-full bg-gray-800 border border-gray-700 rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-blue-500/50">
              <option value="analyst">Analyst</option>
              <option value="viewer">Viewer</option>
              <option value="admin">Admin</option>
              <option value="api_user">API User</option>
            </select>
          </div>
          <div className="flex gap-3 pt-2">
            <Button onClick={handleCreate} loading={creating} className="flex-1">Create User</Button>
            <Button variant="secondary" onClick={() => setShowCreate(false)} className="flex-1">Cancel</Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
