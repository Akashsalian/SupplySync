from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import Shipment
from models import InventoryItem
from schemas import ShipmentCreate, ShipmentRead, ShipmentUpdate, TrackingEventRead
from services.tracking_service import create_shipment, get_history, get_shipment, update_shipment
from services.websocket_manager import manager

router = APIRouter(prefix="/api/shipments", tags=["shipments"])


@router.get("", response_model=list[ShipmentRead])
def list_shipments(db: Session = Depends(get_db)):
    return list(db.scalars(select(Shipment).order_by(Shipment.created_at.desc(), Shipment.id.desc())))


@router.post("", response_model=ShipmentRead, status_code=status.HTTP_201_CREATED)
async def add_shipment(payload: ShipmentCreate, db: Session = Depends(get_db)):
    if payload.is_inbound_replenishment and payload.inventory_item_id is None:
        raise HTTPException(status_code=422, detail="Inbound replenishment shipments require inventory_item_id")
    if payload.inventory_item_id is not None and db.get(InventoryItem, payload.inventory_item_id) is None:
        raise HTTPException(status_code=422, detail="Inventory item not found")
    shipment = create_shipment(db, payload)
    event = {"event": "shipment_created", "shipment_id": shipment.id}
    if shipment.supplier_name:
        event["supplier_name"] = shipment.supplier_name
    await manager.broadcast(event)
    if shipment.is_inbound_replenishment and shipment.inventory_item_id:
        await manager.broadcast({"event": "inventory_updated", "inventory_item_id": shipment.inventory_item_id})
    return shipment


@router.get("/{shipment_id}", response_model=ShipmentRead)
def read_shipment(shipment_id: int, db: Session = Depends(get_db)):
    shipment = get_shipment(db, shipment_id)
    if shipment is None:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return shipment


@router.patch("/{shipment_id}/status", response_model=ShipmentRead)
async def change_status(shipment_id: int, payload: ShipmentUpdate, db: Session = Depends(get_db)):
    shipment = get_shipment(db, shipment_id)
    if shipment is None:
        raise HTTPException(status_code=404, detail="Shipment not found")
    shipment = update_shipment(db, shipment, payload)
    await manager.broadcast({"event": "shipment_updated", "shipment_id": shipment.id})
    if shipment.is_inbound_replenishment and shipment.inventory_item_id:
        await manager.broadcast({"event": "inventory_updated", "inventory_item_id": shipment.inventory_item_id})
    return shipment


@router.get("/{shipment_id}/history", response_model=list[TrackingEventRead])
def shipment_history(shipment_id: int, db: Session = Depends(get_db)):
    if get_shipment(db, shipment_id) is None:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return get_history(db, shipment_id)
