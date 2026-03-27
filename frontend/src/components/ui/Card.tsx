import clsx from 'clsx'

interface CardProps {
  children: React.ReactNode
  className?: string
  glow?: boolean
  onClick?: () => void
}

export function Card({ children, className, glow, onClick }: CardProps) {
  return (
    <div
      onClick={onClick}
      className={clsx(
        'bg-gray-900 border border-gray-800 rounded-2xl',
        glow && 'shadow-lg shadow-blue-500/5',
        onClick && 'cursor-pointer hover:border-gray-700 hover:shadow-xl hover:shadow-blue-500/10 transition-all duration-200',
        className
      )}
    >
      {children}
    </div>
  )
}
