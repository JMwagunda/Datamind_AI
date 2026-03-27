import clsx from 'clsx'

interface ProgressBarProps {
  value: number
  label?: string
  sublabel?: string
  variant?: 'blue' | 'green' | 'amber'
  animated?: boolean
}

export function ProgressBar({ value, label, sublabel, variant = 'blue', animated = true }: ProgressBarProps) {
  const pct = Math.min(100, Math.max(0, value))
  return (
    <div className="w-full space-y-2">
      {(label || sublabel) && (
        <div className="flex justify-between items-center">
          {label && <span className="text-sm font-medium text-gray-300">{label}</span>}
          {sublabel && <span className="text-sm text-gray-500">{sublabel}</span>}
        </div>
      )}
      <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
        <div
          className={clsx(
            'h-full rounded-full transition-all duration-500',
            animated && pct > 0 && pct < 100 && 'animate-pulse',
            {
              'bg-gradient-to-r from-blue-600 to-blue-400': variant === 'blue',
              'bg-gradient-to-r from-emerald-600 to-emerald-400': variant === 'green',
              'bg-gradient-to-r from-amber-600 to-amber-400': variant === 'amber',
            }
          )}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}
