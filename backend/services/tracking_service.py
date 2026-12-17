from sqlalchemy import select
from sqlalchemy.orm import Session

from models import InventoryItem, InventoryMovement, Shipment, ShipmentInventoryReceipt, TrackingEvent
from schemas import ShipmentCreate, ShipmentUpdate
from services.location_service import resolve_location


def create_shipment(db: Session, payload: ShipmentCreate, inventory_item_id: int | None = None, inbound: bool = False) -> Shipment:
    inventory_item_id = inventory_item_id if inventory_item_id is not None else payload.inventory_item_id
    inbound = inbound or payload.is_inbound_replenishment
    location = resolve_location(payload.current_location or payload.origin)
    shipment = Shipment(
        tracking_id="PENDING",
        product_name=payload.product_name,
        quantity=payload.quantity,
        origin=payload.origin,
        destination=payload.destination,
        current_location=payload.current_location or payload.origin,
        status="pending",
        expected_delivery=payload.expected_delivery,
        inventory_item_id=inventory_item_id,
        is_inbound_replenishment=inbound,
        supplier_name=payload.supplier_name,
        latitude=location["latitude"] if location else None, longitude=location["longitude"] if location else None,
        resolved_location=location["display_name"] if location else None, location_source=location["source"] if location else "unresolved",
    )
    try:
        db.add(shipment)
        db.flush()
        shipment.tracking_id = f"SHP-{1000 + shipment.id}"
        db.add(TrackingEvent(shipment_id=shipment.id, status="pending", location=shipment.current_location, note=payload.note or "Shipment created", latitude=shipment.latitude, longitude=shipment.longitude, resolved_location=shipment.resolved_location, location_source=shipment.location_source))
        db.commit()
        db.refresh(shipment)
        return shipment
    except Exception:
        db.rollback()
        raise


def update_shipment(db: Session, shipment: Shipment, payload: ShipmentUpdate) -> Shipment:
    try:
        location = resolve_location(payload.current_location)
        shipment.status = payload.status.value
        shipment.current_location = payload.current_location
        shipment.latitude = location["latitude"] if location else None
        shipment.longitude = location["longitude"] if location else None
        shipment.resolved_location = location["display_name"] if location else None
        shipment.location_source = location["source"] if location else "unresolved"
        db.add(TrackingEvent(
            shipment_id=shipment.id,
            status=payload.status.value,
            location=payload.current_location,
            note=payload.note,
            latitude=shipment.latitude, longitude=shipment.longitude, resolved_location=shipment.resolved_location, location_source=shipment.location_source,
        ))
        # Receipt is exactly-once: a unique receipt row prevents repeated delivered updates
        # from changing physical stock more than once.
        if payload.status.value == "delivered" and shipment.is_inbound_replenishment and shipment.inventory_item_id:
            if db.query(ShipmentInventoryReceipt).filter_by(shipment_id=shipment.id).first() is None:
                item = db.get(InventoryItem, shipment.inventory_item_id)
                if item:
                    item.current_stock += shipment.quantity
                    db.add(InventoryMovement(inventory_item_id=item.id, movement_type="shipment_receipt", quantity=shipment.quantity, shipment_id=shipment.id, note=f"Inbound shipment {shipment.tracking_id} received"))
                    db.add(ShipmentInventoryReceipt(shipment_id=shipment.id, inventory_item_id=item.id))
        db.commit()
        db.refresh(shipment)
        return shipment
    except Exception:
        db.rollback()
        raise


def get_shipment(db: Session, shipment_id: int) -> Shipment | None:
    return db.get(Shipment, shipment_id)


def get_history(db: Session, shipment_id: int) -> list[TrackingEvent]:
    return list(db.scalars(select(TrackingEvent).where(TrackingEvent.shipment_id == shipment_id).order_by(TrackingEvent.timestamp, TrackingEvent.id)))
