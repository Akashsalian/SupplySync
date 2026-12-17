# SupplySync frontend

React/Vite interface for the SupplySync FastAPI shipment tracker. It uses the real backend only: REST requests for records and a reconnecting native WebSocket for creation/update events.

## Run

```powershell
cd C:\Users\User\Desktop\projects\SupplySync\frontend
npm install
npm run dev
```

Open `http://localhost:5174`. The backend must be running at `http://127.0.0.1:8000`.

For a phone demo on the Windows Mobile Hotspot, run Vite normally and open `http://192.168.137.1:5174` on the phone. The frontend automatically uses the browser's LAN hostname for REST and WebSocket requests, so it reaches `192.168.137.1:8000` rather than the phone's loopback address.

`VITE_API_URL` and `VITE_WS_URL` can be configured in `.env.local`; a local default is included for this development workspace. The 30-minute Shipment Heartbeat is a client-only, configurable rule-based indicator. It never modifies records or represents GPS/AI prediction.
