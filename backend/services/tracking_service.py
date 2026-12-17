from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Shipment, TrackingEvent
from schemas import ShipmentCreate, ShipmentUpdate


def create_shipment(db: Session, payload: ShipmentCreate) -> Shipment:
    shipment = Shipment(
        tracking_id="PENDING",
        product_name=payload.product_name,
        quantity=payload.quantity,
        origin=payload.origin,
        destination=payload.destination,
        current_location=payload.origin,
        status="pending",
        expected_delivery=payload.expected_delivery,
    )
    try:
        db.add(shipment)
        db.flush()
        shipment.tracking_id = f"SHP-{1000 + shipment.id}"
        db.add(TrackingEvent(shipment_id=shipment.id, status="pending", location=payload.origin, note="Shipment created"))
        db.commit()
        db.refresh(shipment)
        return shipment
    except Exception:
        db.rollback()
        raise


def update_shipment(db: Session, shipment: Shipment, payload: ShipmentUpdate) -> Shipment:
    try:
        shipment.status = payload.status.value
        shipment.current_location = payload.current_location
        db.add(TrackingEvent(
            shipment_id=shipment.id,
            status=payload.status.value,
            location=payload.current_location,
            note=payload.note,
        ))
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
