import { useEffect, useRef, useState } from 'react'
import { websocketUrl } from '../services/network'

export function useShipmentWebSocket(onEvent) {
  const [connection, setConnection] = useState('connecting')
  const callback = useRef(onEvent); callback.current = onEvent
  useEffect(() => {
    let socket, retry, poll, stopped = false, attempt = 0
    const startPolling = () => { if (!poll) poll = setInterval(() => callback.current?.({ event: 'poll' }), 15000) }
    const connect = () => {
      if (stopped) return
      setConnection(attempt ? 'reconnecting' : 'connecting')
      try { socket = new WebSocket(websocketUrl) } catch { startPolling(); setConnection('polling'); return schedule() }
      socket.onopen = () => { attempt = 0; clearInterval(poll); poll = null; setConnection('live'); callback.current?.({ event: 'reconnected' }) }
      socket.onmessage = event => { try { const data = JSON.parse(event.data); if ((['shipment_created', 'shipment_updated'].includes(data.event) && Number.isInteger(data.shipment_id)) || (data.event === 'inventory_updated' && Number.isInteger(data.inventory_item_id))) callback.current?.(data) } catch { /* ignore malformed data */ } }
      socket.onerror = () => socket.close()
      socket.onclose = () => { if (!stopped) { startPolling(); setConnection('polling'); schedule() } }
    }
    const schedule = () => { clearTimeout(retry); retry = setTimeout(() => { attempt += 1; connect() }, Math.min(1000 * 2 ** attempt, 30000)) }
    connect()
    return () => { stopped = true; clearTimeout(retry); clearInterval(poll); socket?.close() }
  }, [])
  return connection
}
