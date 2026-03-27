import { Loader2 } from 'lucide-react'
import clsx from 'clsx'

export function Spinner({ size = 'md', className }: { size?: 'sm' | 'md' | 'lg'; className?: string }) {
  return (
    <Loader2 className={clsx('animate-spin text-blue-400', {
      'w-4 h-4': size === 'sm', 'w-6 h-6': size === 'md', 'w-10 h-10': size === 'lg',
    }, className)} />
  )
}
