from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import InventoryItem, InventoryMovement
from schemas import InventoryCreate, InventoryRead, InventoryUpdate, MovementCreate, MovementRead, RestockCreate, ShipmentCreate, ShipmentRead
from services.inventory_service import demand_by_day, forecast, movement
from services.tracking_service import create_shipment
from services.websocket_manager import manager

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


def item_or_404(db: Session, item_id: int) -> InventoryItem:
    item = db.get(InventoryItem, item_id)
    if not item: raise HTTPException(404, "Inventory item not found")
    return item


@router.get("/recommendations")
def recommendations(db: Session = Depends(get_db)):
    rows = []
    for item in db.scalars(select(InventoryItem).order_by(InventoryItem.product_name)):
        report = forecast(db, item, 14)
        if report["urgency"] in {"critical", "warning"}: rows.append({"item": InventoryRead.model_validate(item).model_dump(mode="json"), "forecast": report})
    return rows


@router.get("", response_model=list[InventoryRead])
def list_inventory(db: Session = Depends(get_db)):
    return list(db.scalars(select(InventoryItem).order_by(InventoryItem.product_name)))


@router.post("", response_model=InventoryRead, status_code=status.HTTP_201_CREATED)
async def add_inventory(payload: InventoryCreate, db: Session = Depends(get_db)):
    if db.scalar(select(InventoryItem).where(InventoryItem.sku == payload.sku)): raise HTTPException(409, "SKU already exists")
    data = payload.model_dump()
    data["warehouse_location"] = "Bengaluru"
    data["initial_stock"] = data["current_stock"]
    item = InventoryItem(**data); db.add(item); db.commit(); db.refresh(item)
    await manager.broadcast({"event": "inventory_updated", "inventory_item_id": item.id})
    return item


@router.get("/{item_id}", response_model=InventoryRead)
def get_inventory(item_id: int, db: Session = Depends(get_db)): return item_or_404(db, item_id)


@router.patch("/{item_id}", response_model=InventoryRead)
async def edit_inventory(item_id: int, payload: InventoryUpdate, db: Session = Depends(get_db)):
    item = item_or_404(db, item_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit(); db.refresh(item)
    await manager.broadcast({"event": "inventory_updated", "inventory_item_id": item.id})
    return item


@router.post("/{item_id}/consume", response_model=MovementRead)
async def consume(item_id: int, payload: MovementCreate, db: Session = Depends(get_db)):
    try: record = movement(db, item_or_404(db, item_id), "consumption", payload.quantity, payload.note)
    except ValueError as error: raise HTTPException(422, str(error))
    await manager.broadcast({"event": "inventory_updated", "inventory_item_id": item_id}); return record


@router.post("/{item_id}/receive", response_model=MovementRead)
async def receive(item_id: int, payload: MovementCreate, db: Session = Depends(get_db)):
    record = movement(db, item_or_404(db, item_id), "manual_receipt", payload.quantity, payload.note)
    await manager.broadcast({"event": "inventory_updated", "inventory_item_id": item_id}); return record


@router.get("/{item_id}/history", response_model=list[MovementRead])
def history(item_id: int, db: Session = Depends(get_db)):
    item_or_404(db, item_id); return list(db.scalars(select(InventoryMovement).where(InventoryMovement.inventory_item_id == item_id).order_by(InventoryMovement.timestamp, InventoryMovement.id)))


@router.get("/{item_id}/demand")
def demand(item_id: int, db: Session = Depends(get_db)):
    item_or_404(db, item_id); return demand_by_day(db, item_id)


@router.get("/{item_id}/forecast")
def item_forecast(item_id: int, days: int = 7, db: Session = Depends(get_db)):
    if days not in {7, 14, 30}: raise HTTPException(422, "days must be 7, 14, or 30")
    return forecast(db, item_or_404(db, item_id), days)


@router.post("/{item_id}/restock", response_model=ShipmentRead, status_code=201)
async def restock(item_id: int, payload: RestockCreate, db: Session = Depends(get_db)):
    if not payload.confirmed: raise HTTPException(422, "Explicit confirmation is required to create a replenishment shipment")
    item = item_or_404(db, item_id)
    if payload.expected_delivery.tzinfo is None: raise HTTPException(422, "expected_delivery must include a timezone")
    shipment = create_shipment(db, ShipmentCreate(product_name=item.product_name, quantity=payload.quantity, origin=payload.origin, destination=payload.destination, expected_delivery=payload.expected_delivery.astimezone(timezone.utc)), inventory_item_id=item.id, inbound=True)
    await manager.broadcast({"event": "shipment_created", "shipment_id": shipment.id}); await manager.broadcast({"event": "inventory_updated", "inventory_item_id": item.id})
    return shipment
