export const statuses = ['pending', 'packed', 'dispatched', 'in_transit', 'out_for_delivery', 'delivered', 'delayed', 'missing']
export const label = value => value?.replaceAll('_', ' ').replace(/\b\w/g, c => c.toUpperCase()) || 'Unknown'
export const formatDate = value => value ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value)) : '—'
export const relativeTime = value => {
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(value)) / 60000))
  if (minutes < 1) return 'just now'; if (minutes < 60) return `${minutes} min ago`
  const hours = Math.floor(minutes / 60); return hours < 24 ? `${hours} hr ago` : `${Math.floor(hours / 24)} days ago`
}
export function heartbeat(shipment, threshold = 30) {
  if (shipment.status === 'delivered') return { level: 'complete', title: 'Delivery Completed', text: 'This shipment has been delivered.' }
  if (['pending', 'packed'].includes(shipment.status)) return { level: 'waiting', title: 'Not Yet In Transit', text: 'Heartbeat monitoring begins once dispatch is recorded.' }
  if (['delayed', 'missing'].includes(shipment.status)) return { level: shipment.status, title: label(shipment.status), text: 'This shipment has an existing operator-reported exception.' }
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(shipment.updated_at)) / 60000))
  if (minutes < threshold) return { level: 'healthy', title: 'Healthy check-in', text: `Reported ${minutes} min ago.` }
  if (minutes < threshold * 2) return { level: 'warning', title: 'Check-in overdue', text: `No report for ${minutes} min. Contact the operator.` }
  return { level: 'risk', title: 'High-risk silence', text: `No report for ${minutes} min. Contact the operator now.` }
}
export const isOverdue = shipment => shipment.status !== 'delivered' && new Date(shipment.expected_delivery) < new Date()
