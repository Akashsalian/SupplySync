import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from database import Base, engine, migrate_shipment_inventory_columns
from routers.dashboard import router as dashboard_router
from routers.inventory import router as inventory_router
from routers.locations import router as locations_router
from routers.orders import router as orders_router
from routers.shipments import router as shipments_router
from services.websocket_manager import manager

Base.metadata.create_all(bind=engine)
migrate_shipment_inventory_columns()

app = FastAPI(title="SupplySync Shipment Tracker", version="1.0.0")

default_origins = {
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://172.16.66.184:5174",
    "http://192.168.137.1:5174",
}
configured_origins = {origin.strip() for origin in os.getenv("TRUSTED_ORIGINS", "").split(",") if origin.strip()}
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(default_origins | configured_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}


@app.websocket("/ws/shipments")
async def shipment_socket(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        manager.disconnect(websocket)


app.include_router(shipments_router)
app.include_router(dashboard_router)
app.include_router(inventory_router)
app.include_router(locations_router)
app.include_router(orders_router)
