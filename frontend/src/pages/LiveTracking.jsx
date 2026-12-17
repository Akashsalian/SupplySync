import { useEffect, useMemo, useState } from 'react'
import { CircleMarker, MapContainer, Marker, Polyline, Popup, TileLayer, Tooltip, useMap } from 'react-leaflet'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { AlertTriangle, ChevronRight, MapPinned, Radio, Route, Truck } from 'lucide-react'
import { useShipments } from '../context/ShipmentContext'
import { getShipmentHistory, updateShipmentStatus } from '../services/api'
import { heartbeat, label, relativeTime } from '../utils/shipment'
import { ErrorNotice, Loading, StatusBadge } from '../components/common/UI'

const journey = [
  { name: 'Bengaluru', point: [12.9716, 77.5946], status: 'dispatched' },
  { name: 'Ramanagara', point: [12.7211, 77.2811], status: 'in_transit' },
  { name: 'Mandya', point: [12.5239, 76.8950], status: 'in_transit' },
  { name: 'Mysuru', point: [12.2958, 76.6394], status: 'out_for_delivery' },
]

const truckIcon = L.divIcon({ className: 'truck-marker', html: '<span>▰</span>', iconSize: [30, 30], iconAnchor: [15, 15] })
const normalise = value => value?.toLowerCase().replace(/[^a-z]/g, '') || ''
const checkpointIndex = location => journey.findIndex(stop => normalise(location).includes(normalise(stop.name)))
function FitRoute({ points }) { const map = useMap(); useEffect(() => { map.fitBounds(points, { padding: [38, 38] }) }, [map, points]); return null }

export default function LiveTracking() {
  const { shipments, loading, error: apiError, refresh } = useShipments()
  const [selectedId, setSelectedId] = useState(''), [history, setHistory] = useState([]), [historyError, setHistoryError] = useState(''), [mapError, setMapError] = useState(false), [saving, setSaving] = useState(false)
  const candidates = shipments.filter(s => normalise(s.origin).includes('bengaluru') && normalise(s.destination).includes('mysuru'))
  const shipment = shipments.find(s => s.id === Number(selectedId)) || candidates[0] || shipments[0]
  useEffect(() => { if (shipment) setSelectedId(String(shipment.id)) }, [shipment?.id])
  useEffect(() => { if (!shipment) return; getShipmentHistory(shipment.id).then(setHistory).catch(err => setHistoryError(err.message)) }, [shipment?.id, shipments])
  if (loading) return <Loading />
  if (apiError && !shipments.length) return <ErrorNotice>{apiError}</ErrorNotice>
  if (!shipment) return <div className="empty"><strong>No shipment to map yet</strong><p>Create a Bengaluru-to-Mysuru shipment, then return to this simulator.</p></div>
  const mappedIndex = checkpointIndex(shipment.current_location)
  const locationMapped = mappedIndex >= 0
  const currentIndex = locationMapped ? mappedIndex : 0
  const current = journey[currentIndex]
  const next = locationMapped ? journey[currentIndex + 1] : null
  const beat = heartbeat(shipment)
  const knownHistory = history.filter(event => journey.some(stop => normalise(event.location).includes(normalise(stop.name))))
  const moveNext = async () => {
    if (!next) return
    setSaving(true); setHistoryError('')
    try {
      await updateShipmentStatus(shipment.id, { status: next.status, current_location: next.name, note: `Demo checkpoint: operator reported arrival at ${next.name}.` })
      await refresh()
    } catch (err) { setHistoryError(err.message) } finally { setSaving(false) }
  }
  return <><section className="tracking-hero"><div><p className="eyebrow">SIMULATED CHECKPOINT TRACKING</p><h2>Watch the paper run<br /><em>move through Karnataka.</em></h2><p>Demonstration route: Bengaluru → Ramanagara → Mandya → Mysuru. This uses manually reported operator checkpoints, not live GPS.</p></div><div className="simulation-chip"><Radio size={16}/> DEMO MODE · NOT GPS</div></section>{historyError && <ErrorNotice>{historyError}</ErrorNotice>}{!locationMapped && <ErrorNotice>“{shipment.current_location}” does not match a configured demo checkpoint, so no truck marker is shown. Choose a mapped demo shipment or record a recognised operator location.</ErrorNotice>}<div className="tracking-layout"><section className="map-card"><div className="map-toolbar"><div><p className="eyebrow">LIVE ROUTE CANVAS</p><h3>{shipment.tracking_id} · {shipment.product_name}</h3></div><select value={shipment.id} onChange={e => setSelectedId(e.target.value)} aria-label="Select shipment for route map">{shipments.map(s => <option value={s.id} key={s.id}>{s.tracking_id} — {s.product_name}</option>)}</select></div>{mapError ? <div className="map-fallback"><AlertTriangle size={28}/><strong>Map tiles are unavailable</strong><p>The shipment record and checkpoint controls still work. Check your network, then reload this page to restore OpenStreetMap tiles.</p></div> : <MapContainer className="route-map" center={[12.64, 77.12]} zoom={9} scrollWheelZoom={false}><FitRoute points={journey.map(stop => stop.point)} /><TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="© OpenStreetMap contributors" eventHandlers={{ tileerror: () => setMapError(true) }} /><Polyline positions={journey.map(stop => stop.point)} pathOptions={{ color: '#1d503b', weight: 4, dashArray: '7 7' }} />{journey.map((stop, index) => <CircleMarker key={stop.name} center={stop.point} radius={locationMapped && index <= currentIndex ? 9 : 6} pathOptions={{ color: '#103d2d', fillColor: locationMapped && index <= currentIndex ? '#c49a45' : '#faf7ea', fillOpacity: 1, weight: 2 }}><Tooltip>{stop.name}</Tooltip><Popup><b>{stop.name}</b><br />{index === 0 ? 'Origin' : index === journey.length - 1 ? 'Destination' : 'Demo checkpoint'}</Popup></CircleMarker>)}{locationMapped && <Marker position={current.point} icon={truckIcon}><Popup><b>Last operator-reported truck location</b><br />{current.name}<br /><small>Simulated map position based on current_location.</small></Popup></Marker>}</MapContainer>}</section><aside className="card operator-panel"><div className="card-title"><div><p className="eyebrow">DELIVERY OPERATOR</p><h3>Checkpoint console</h3></div><Truck size={21}/></div><StatusBadge status={shipment.status}/><div className="operator-location"><MapPinned size={21}/><div><span>Last reported location</span><b>{shipment.current_location}</b><small>Updated {relativeTime(shipment.updated_at)}</small></div></div><div className={`heartbeat ${beat.level}`}><p className="eyebrow">HEARTBEAT</p><b>{beat.title}</b><small>{beat.text}</small></div>{next ? <><div className="next-stop"><span>Next simulated checkpoint</span><b>{next.name}</b><small>Will be saved as {label(next.status)} and broadcast to connected dashboards.</small></div><button className="button wide" disabled={saving} onClick={moveNext}>{saving ? 'Saving checkpoint…' : <><ChevronRight size={18}/> Next checkpoint: {next.name}</>}</button></> : <div className="success"><Route size={18}/> {locationMapped ? 'Final demo checkpoint reached. Use the shipment details page to mark delivery when confirmed.' : 'Checkpoint control is paused until the operator reports a mapped demo location.'}</div>}<p className="operator-disclaimer">Demo control only. It writes an operator-reported location update to the real shipment record; it does not retrieve GPS data.</p></aside></div><section className="card checkpoint-strip"><div className="card-title"><div><p className="eyebrow">PERSISTED CHECKPOINT HISTORY</p><h3>Route evidence</h3></div></div><div className="checkpoint-row">{journey.map((stop, index) => { const recorded = knownHistory.some(event => normalise(event.location).includes(normalise(stop.name))) || index === 0; return <div className={recorded ? 'checkpoint recorded' : 'checkpoint'} key={stop.name}><i>{index + 1}</i><b>{stop.name}</b><small>{recorded ? 'Recorded' : 'Pending'}</small></div> })}</div></section></>
}
