import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { Activity, Boxes, ClipboardPlus, Leaf, LayoutDashboard, Map, Menu, PackageSearch, Search, Smartphone, Sparkles, X } from 'lucide-react'
import { Connection } from '../common/UI'
import { useShipments } from '../../context/ShipmentContext'

const nav = [[ '/', 'Overview', LayoutDashboard ], ['/shipments', 'Shipments', PackageSearch], ['/create', 'Add Product', ClipboardPlus], ['/tracking', 'Live Tracking', Map], ['/inventory', 'Inventory', Boxes], ['/predictor', 'Inventory Predictor', Sparkles], ['/supplier', 'Customer Delivery Portal', Smartphone], ['/sustainability', 'Sustainable Logistics', Leaf]]
export default function AppLayout() {
  const [open, setOpen] = useState(false); const { connection, apiStatus } = useShipments(); const location = useLocation()
  const title = nav.find(([path]) => path === location.pathname)?.[1] || (location.pathname.includes('/shipments/') ? 'Shipment Details' : 'Shipment Control')
  return <div className="shell"><aside className={open ? 'sidebar open' : 'sidebar'}><button className="mobile-close" onClick={() => setOpen(false)}><X /></button><div className="brand"><span>SUPPLY</span><b>SYNC</b><small>Track smarter.<br />Deliver better. Waste less.</small></div><nav>{nav.map(([to, text, Icon]) => <NavLink key={to} to={to} end={to === '/'} onClick={() => setOpen(false)}><Icon size={18} />{text}</NavLink>)}</nav><div className="side-bottom"><Connection state={apiStatus} label="API" /><Connection state={connection} label="WebSocket" /><div className="checkpoint"><Activity size={15} /> CHECKPOINT 02</div></div></aside><main><header><button className="menu" onClick={() => setOpen(true)}><Menu /></button><div><div className="crumb">SUPPLYSYNC / {title.toUpperCase()}</div><h1>{title}</h1></div><div className="top-meta"><Search size={17} /><span>{new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date())}</span><Connection state={apiStatus} label="API" /><Connection state={connection} label="WebSocket" /></div></header><div className="content"><Outlet /></div></main></div>
}
