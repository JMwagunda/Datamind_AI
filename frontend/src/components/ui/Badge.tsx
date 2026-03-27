import clsx from 'clsx'

type BadgeVariant = 'blue' | 'green' | 'amber' | 'red' | 'purple' | 'gray'

export function Badge({ children, variant = 'blue' }: { children: React.ReactNode; variant?: BadgeVariant }) {
  return (
    <span className={clsx(
      'inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold tracking-wide',
      {
        'bg-blue-500/10 text-blue-400 border border-blue-500/20': variant === 'blue',
        'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20': variant === 'green',
        'bg-amber-500/10 text-amber-400 border border-amber-500/20': variant === 'amber',
        'bg-red-500/10 text-red-400 border border-red-500/20': variant === 'red',
        'bg-purple-500/10 text-purple-400 border border-purple-500/20': variant === 'purple',
        'bg-gray-500/10 text-gray-400 border border-gray-500/20': variant === 'gray',
      }
    )}>
      {children}
    </span>
  )
}
