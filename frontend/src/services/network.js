const localHosts = new Set(['localhost', '127.0.0.1'])
const browserHost = window.location.hostname
const isLocalPage = localHosts.has(browserHost)

// Local development honours .env.local. A page opened through a LAN interface
// must use that same interface for API/WebSocket traffic: mobile devices cannot
// reach the laptop's 127.0.0.1 loopback adapter.
export const apiBaseUrl = isLocalPage
  ? (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000')
  : `http://${browserHost}:8000`

export const websocketUrl = isLocalPage
  ? (import.meta.env.VITE_WS_URL || 'ws://127.0.0.1:8000/ws/shipments')
  : `ws://${browserHost}:8000/ws/shipments`
