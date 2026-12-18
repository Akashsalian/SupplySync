from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import CustomerOrder, InventoryItem, InventoryMovement, Shipment, TrackingEvent
from schemas import CustomerOrderCreate, CustomerOrderRead, ShipmentRead
from services.location_service import resolve_location
from services.websocket_manager import manager

DESTINATIONS = {"Mysuru", "Mangaluru", "Hassan", "Tumakuru", "Puttur"}
ROUTES = {
    "Mysuru": ["Bengaluru", "Bidadi", "Ramanagara", "Mandya", "Mysuru"],
    "Mangaluru": ["Bengaluru", "Tumakuru", "Hassan", "Sakleshpur", "Mangaluru"],
    "Hassan": ["Bengaluru", "Tumakuru", "Gubbi", "Channarayapatna", "Hassan"],
    "Tumakuru": ["Bengaluru", "Nelamangala", "Dabaspet", "Sira", "Tumakuru"],
    "Puttur": ["Bengaluru", "Tumakuru", "Hassan", "Sakleshpur", "Puttur"],
}
router = APIRouter(prefix="/api/orders", tags=["orders"])

@router.get("/routes/{destination}")
def route(destination: str):
    if destination not in ROUTES: raise HTTPException(404, "Unsupported destination")
    return {"destination": destination, "checkpoints": ROUTES[destination], "note": "Manual reported checkpoints; not a GPS or road-route claim."}

@router.get("", response_model=list[CustomerOrderRead])
def list_orders(db: Session = Depends(get_db)):
    return list(db.scalars(select(CustomerOrder).order_by(CustomerOrder.created_at.desc())))

@router.post("", response_model=ShipmentRead, status_code=status.HTTP_201_CREATED)
async def create_order(payload: CustomerOrderCreate, db: Session = Depends(get_db)):
    if payload.destination not in DESTINATIONS: raise HTTPException(422, "Destination must be one of the supported delivery cities")
    if payload.expected_delivery.tzinfo is None: raise HTTPException(422, "expected_delivery must include timezone")
    if payload.client_request_id:
        duplicate = db.scalar(select(CustomerOrder).where(CustomerOrder.client_request_id == payload.client_request_id))
        if duplicate:
            shipment = db.scalar(select(Shipment).where(Shipment.customer_order_id == duplicate.id))
            return shipment
    if not payload.customer_name.strip() or not payload.delivery_person_name.strip():
        raise HTTPException(422, "Customer and delivery person names must not be blank")
    item = db.get(InventoryItem, payload.inventory_item_id)
    if not item: raise HTTPException(404, "Inventory item not found")
    try:
        # Conditional decrement makes stock reservation atomic even when two
        # requests read the same available quantity concurrently.
        reserved = db.execute(update(InventoryItem).where(
            InventoryItem.id == item.id, InventoryItem.current_stock >= payload.quantity
        ).values(current_stock=InventoryItem.current_stock - payload.quantity))
        if reserved.rowcount != 1:
            db.rollback()
            raise HTTPException(422, "Requested quantity exceeds available stock")
        db.refresh(item)
        order = CustomerOrder(customer_name=payload.customer_name.strip(), delivery_person_name=payload.delivery_person_name.strip(), inventory_item_id=item.id, quantity=payload.quantity, unit_price=item.price_per_unit, total_price=round(item.price_per_unit * payload.quantity, 2), destination=payload.destination, client_request_id=payload.client_request_id)
        db.add(order); db.flush()
        db.add(InventoryMovement(inventory_item_id=item.id, movement_type="consumption", quantity=payload.quantity, note=f"Customer order {order.id}: {order.customer_name}"))
        location = resolve_location("Bengaluru")
        shipment = Shipment(tracking_id="PENDING", product_name=item.product_name, quantity=payload.quantity, origin="Bengaluru", destination=payload.destination, current_location="Bengaluru", status="pending", expected_delivery=payload.expected_delivery.astimezone(timezone.utc), inventory_item_id=item.id, customer_name=order.customer_name, delivery_person_name=order.delivery_person_name, customer_order_id=order.id, is_outgoing_delivery=True, latitude=location["latitude"], longitude=location["longitude"], resolved_location=location["display_name"], location_source=location["source"])
        db.add(shipment); db.flush(); shipment.tracking_id=f"SHP-{1000+shipment.id}"
        db.add(TrackingEvent(shipment_id=shipment.id,status="pending",location="Bengaluru",note=f"Customer order {order.id} confirmed",latitude=shipment.latitude,longitude=shipment.longitude,resolved_location=shipment.resolved_location,location_source=shipment.location_source))
        db.commit(); db.refresh(shipment)
    except HTTPException:
        raise
    except IntegrityError:
        db.rollback()
        # A duplicated idempotency key raced another request. Return its
        # already-created shipment without reserving stock a second time.
        if payload.client_request_id:
            duplicate = db.scalar(select(CustomerOrder).where(CustomerOrder.client_request_id == payload.client_request_id))
            if duplicate:
                shipment = db.scalar(select(Shipment).where(Shipment.customer_order_id == duplicate.id))
                if shipment:
                    return shipment
        raise
    except Exception:
        db.rollback(); raise
    await manager.broadcast({"event":"shipment_created","shipment_id":shipment.id,"customer_name":shipment.customer_name,"delivery_person_name":shipment.delivery_person_name})
    await manager.broadcast({"event":"inventory_updated","inventory_item_id":item.id})
    await manager.broadcast({"event":"shortage_prediction_updated","inventory_item_id":item.id,"reason":"customer_purchase"})
    return shipment

@router.post("/{order_id}/cancel", response_model=CustomerOrderRead)
async def cancel_order(order_id: int, db: Session = Depends(get_db)):
    order=db.get(CustomerOrder,order_id)
    if not order: raise HTTPException(404,"Order not found")
    shipment=db.scalar(select(Shipment).where(Shipment.customer_order_id==order.id))
    if order.status=="cancelled": return order
    if shipment and shipment.status not in {"pending","packed"}: raise HTTPException(422,"Dispatched orders cannot be cancelled")
    item=db.get(InventoryItem,order.inventory_item_id)
    try:
        # The status predicate makes a repeated cancellation idempotent under
        # concurrent requests: only its successful transition releases stock.
        changed = db.execute(update(CustomerOrder).where(CustomerOrder.id == order.id, CustomerOrder.status != "cancelled").values(status="cancelled", cancelled_at=datetime.now(timezone.utc)))
        if changed.rowcount != 1:
            db.rollback(); db.refresh(order); return order
        item.current_stock+=order.quantity
        db.add(InventoryMovement(inventory_item_id=item.id,movement_type="order_cancel_release",quantity=order.quantity,note=f"Cancelled customer order {order.id}")); db.commit(); db.refresh(order)
    except Exception: db.rollback();raise
    await manager.broadcast({"event":"inventory_updated","inventory_item_id":item.id})
    await manager.broadcast({"event":"shortage_prediction_updated","inventory_item_id":item.id,"reason":"order_cancelled"})
    return order
