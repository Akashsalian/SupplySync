const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

async function request(path, options = {}) {
  let response
  try { response = await fetch(`${API_URL}${path}`, { headers: { 'Content-Type': 'application/json', ...options.headers }, ...options }) }
  catch { throw new Error('Cannot reach the SupplySync backend. Check that it is running on port 8000.') }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = Array.isArray(body?.detail) ? body.detail.map(item => item.msg).join(', ') : body?.detail
    throw new Error(detail || `Request failed (${response.status})`)
  }
  if (body === null) throw new Error('Backend returned an invalid response.')
  return body
}

export const checkHealth = () => request('/api/health')
export const getShipments = () => request('/api/shipments')
export const createShipment = data => request('/api/shipments', { method: 'POST', body: JSON.stringify(data) })
export const getShipment = id => request(`/api/shipments/${id}`)
export const updateShipmentStatus = (id, data) => request(`/api/shipments/${id}/status`, { method: 'PATCH', body: JSON.stringify(data) })
export const getShipmentHistory = id => request(`/api/shipments/${id}/history`)
export const getDashboardStats = () => request('/api/dashboard')
