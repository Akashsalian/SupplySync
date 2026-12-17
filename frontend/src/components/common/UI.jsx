import { AlertCircle, LoaderCircle, Wifi, WifiOff } from 'lucide-react'
import { label } from '../../utils/shipment'
export function StatusBadge({ status }) { return <span className={`badge ${status}`}>{label(status)}</span> }
export function Loading() { return <div className="loading"><LoaderCircle size={20} /> Synchronizing shipment records…</div> }
export function ErrorNotice({ children }) { return <div className="error"><AlertCircle size={18} /> {children}</div> }
export function Connection({ state, label = 'WebSocket' }) { const live = state === 'live' || state === 'online'; const copy = live ? `${label} live` : state === 'offline' ? `${label} unavailable` : state === 'polling' ? `${label} polling fallback` : state === 'reconnecting' ? `${label} reconnecting` : `${label} connecting`; return <span className={`connection ${live ? 'live' : ''}`}>{live ? <Wifi size={15} /> : <WifiOff size={15} />}{copy}</span> }
export function Empty({ title = 'No shipments yet', text = 'Create the first shipment to begin tracking.' }) { return <div className="empty"><strong>{title}</strong><p>{text}</p></div> }
