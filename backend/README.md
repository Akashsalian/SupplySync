# SupplySync backend

Real-time, manually updated shipment tracking for the Branch Wars Shipment Tracker checkpoint. It records shipment history atomically, calculates the dashboard from the database, and sends lightweight WebSocket notifications after commits.

## Run on Windows PowerShell

```powershell
cd C:\Users\User\Desktop\projects\SupplySync\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn main:app --reload --workers 1
```

Open Swagger at `http://127.0.0.1:8000/docs`. Use one worker: WebSocket connections are held in this process's memory.

Optional fictional demo data (with the server stopped):

```powershell
python seed.py
```

## Configuration

`DATABASE_URL` defaults to `sqlite:///./supplysync.db`. Add comma-separated extra development frontend origins with `TRUSTED_ORIGINS`, for example:

```powershell
$env:TRUSTED_ORIGINS = "http://localhost:3000"
```

## Test

```powershell
pytest -q
```

The tests use an isolated SQLite test database and cover the API lifecycle, validation, dashboard/overdue calculation, persistence after an application restart, and WebSocket events.

## Checkpoint 2 inventory

`/api/inventory` provides item, movement, demand, forecast, recommendation and confirmed-restock APIs. Forecasts use the trailing seven observed UTC consumption dates (or an explicitly labelled manual estimate), apply reliable inbound arrivals before daily demand, and never treat unlinked shipments as stock.

Create the optional idempotent demo after the server is stopped:

```powershell
python seed_inventory.py
```

## Judge demo notes

Create a shipment: it begins `pending` at its origin and gets a unique `SHP-` tracking ID. Update it at each manually reported location; the shipment and its permanent timeline entry are committed together. Connected clients receive an event only after that commit, then fetch current details, history, and dashboard totals. This supports reliable traceability (SDG 9), and can help avoid lost shipments and unnecessary replacement orders (SDG 12/13) without claiming measured environmental savings.
