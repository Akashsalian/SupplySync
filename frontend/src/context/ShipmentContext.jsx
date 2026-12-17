import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { getDashboardStats, getInventory, getShipments } from '../services/api'
import { useShipmentWebSocket } from '../hooks/useShipmentWebSocket'

const ShipmentContext = createContext(null)
export function ShipmentProvider({ children }) {
  const [shipments, setShipments] = useState([]), [dashboard, setDashboard] = useState(null), [inventory, setInventory] = useState([])
  const [loading, setLoading] = useState(true), [error, setError] = useState(''), [syncedAt, setSyncedAt] = useState(null)
  const [apiStatus, setApiStatus] = useState('checking')
  const [activity, setActivity] = useState([])
  const refresh = useCallback(async (event) => {
    try {
      const [all, stats, items] = await Promise.all([getShipments(), getDashboardStats(), getInventory()])
      setShipments(all); setDashboard(stats); setInventory(items); setError(''); setApiStatus('online'); setSyncedAt(new Date())
      if (event?.shipment_id) setActivity(feed => [{ ...event, timestamp: new Date().toISOString() }, ...feed].slice(0, 8))
    } catch (err) { setError(err.message); setApiStatus('offline') } finally { setLoading(false) }
  }, [])
  useEffect(() => { refresh() }, [refresh])
  const connection = useShipmentWebSocket(refresh)
  const value = useMemo(() => ({ shipments, dashboard, inventory, loading, error, apiStatus, syncedAt, activity, refresh, connection }), [shipments, dashboard, inventory, loading, error, apiStatus, syncedAt, activity, refresh, connection])
  return <ShipmentContext.Provider value={value}>{children}</ShipmentContext.Provider>
}
export const useShipments = () => useContext(ShipmentContext)
