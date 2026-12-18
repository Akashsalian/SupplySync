import { apiBaseUrl } from './network'

async function request(path, options = {}) {
  let response
  try { response = await fetch(`${apiBaseUrl}${path}`, { headers: { 'Content-Type': 'application/json', ...options.headers }, ...options }) }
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
export const getInventory = () => request('/api/inventory')
export const createInventoryItem = data => request('/api/inventory', { method: 'POST', body: JSON.stringify(data) })
export const updateInventoryItem = (id, data) => request(`/api/inventory/${id}`, { method: 'PATCH', body: JSON.stringify(data) })
export const getInventoryForecast = (id, days = 7) => request(`/api/inventory/${id}/forecast?days=${days}`)
export const consumeInventory = (id, data) => request(`/api/inventory/${id}/consume`, { method: 'POST', body: JSON.stringify(data) })
export const receiveInventory = (id, data) => request(`/api/inventory/${id}/receive`, { method: 'POST', body: JSON.stringify(data) })
export const getRecommendations = () => request('/api/inventory/recommendations')
export const createRestock = (id, data) => request(`/api/inventory/${id}/restock`, { method: 'POST', body: JSON.stringify(data) })
export const searchLocations = query => request(`/api/locations/search?query=${encodeURIComponent(query)}`)
export const createCustomerOrder = data => request('/api/orders', { method: 'POST', body: JSON.stringify(data) })
export const getCustomerOrders = () => request('/api/orders')
export const cancelCustomerOrder = id => request(`/api/orders/${id}/cancel`, { method: 'POST' })
export const getDeliveryRoute = destination => request(`/api/orders/routes/${encodeURIComponent(destination)}`)
