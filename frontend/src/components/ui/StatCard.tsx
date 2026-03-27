import type { LucideIcon } from 'lucide-react'
import clsx from 'clsx'

interface StatCardProps {
  label: string
  value: string | number
  icon: LucideIcon
  trend?: { value: string; up: boolean }
  color?: 'blue' | 'green' | 'amber' | 'purple'
}

export function StatCard({ label, value, icon: Icon, trend, color = 'blue' }: StatCardProps) {
  const colorMap = {
    blue:   { bg: 'bg-blue-500/10',   text: 'text-blue-400',   border: 'border-blue-500/20' },
    green:  { bg: 'bg-emerald-500/10', text: 'text-emerald-400', border: 'border-emerald-500/20' },
    amber:  { bg: 'bg-amber-500/10',  text: 'text-amber-400',  border: 'border-amber-500/20' },
    purple: { bg: 'bg-purple-500/10', text: 'text-purple-400', border: 'border-purple-500/20' },
  }
  const c = colorMap[color]
  return (
    <div className="bg-gray-900 border border-gray-800 rounded-2xl p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm text-gray-500 font-medium">{label}</p>
          <p className="text-2xl font-bold text-white mt-1">{value}</p>
          {trend && (
            <p className={clsx('text-xs mt-1', trend.up ? 'text-emerald-400' : 'text-red-400')}>
              {trend.up ? '↑' : '↓'} {trend.value}
            </p>
          )}
        </div>
        <div className={clsx('p-2.5 rounded-xl border', c.bg, c.border)}>
          <Icon className={clsx('w-5 h-5', c.text)} />
        </div>
      </div>
    </div>
  )
}
