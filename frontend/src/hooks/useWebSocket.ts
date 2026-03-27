import { useEffect, useRef, useCallback } from 'react'
import type { WsEvent } from '../types'

interface UseWebSocketOptions {
  onMessage: (event: WsEvent) => void
  onClose?: () => void
  enabled?: boolean
}

export function useWebSocket(url: string | null, options: UseWebSocketOptions) {
  const wsRef = useRef<WebSocket | null>(null)
  const { onMessage, onClose, enabled = true } = options

  const connect = useCallback(() => {
    if (!url || !enabled) return
    if (wsRef.current?.readyState === WebSocket.OPEN) return

    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onmessage = (e) => {
      try { onMessage(JSON.parse(e.data) as WsEvent) } catch { /* ignore parse errors */ }
    }
    ws.onclose = () => { onClose?.() }
    ws.onerror = () => { ws.close() }
  }, [url, enabled, onMessage, onClose])

  useEffect(() => {
    connect()
    return () => { wsRef.current?.close(); wsRef.current = null }
  }, [connect])

  return { close: () => wsRef.current?.close() }
}
