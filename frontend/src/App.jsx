import { Routes, Route } from 'react-router-dom'
import AppLayout from './components/layout/AppLayout'
import Dashboard from './pages/Dashboard'
import Shipments from './pages/Shipments'
import CreateShipment from './pages/CreateShipment'
import ShipmentDetails from './pages/ShipmentDetails'
import Sustainability from './pages/Sustainability'
import LiveTracking from './pages/LiveTracking'
export default function App(){return <Routes><Route element={<AppLayout/>}><Route path="/" element={<Dashboard/>}/><Route path="/shipments" element={<Shipments/>}/><Route path="/shipments/:id" element={<ShipmentDetails/>}/><Route path="/create" element={<CreateShipment/>}/><Route path="/tracking" element={<LiveTracking/>}/><Route path="/sustainability" element={<Sustainability/>}/></Route></Routes>}
