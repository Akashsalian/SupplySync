from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database import get_db
from models import CustomerOrder, InventoryItem, Shipment
from services.inventory_service import forecast
from schemas import DashboardRead, ShipmentStatus

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardRead)
def dashboard(db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Shipment.status, func.count(Shipment.id)).group_by(Shipment.status)).all())
    total = sum(counts.values())
    overdue = db.scalar(select(func.count(Shipment.id)).where(
        Shipment.expected_delivery < datetime.now(timezone.utc), Shipment.status != ShipmentStatus.delivered.value
    )) or 0
    inventory = list(db.scalars(select(InventoryItem)))
    reports = [forecast(db, item) for item in inventory]
    return {"total": total, **{item.value: counts.get(item.value, 0) for item in ShipmentStatus}, "overdue": overdue,
            "total_products": len(inventory), "total_customer_orders": db.scalar(select(func.count(CustomerOrder.id))) or 0,
            "active_outgoing_deliveries": db.scalar(select(func.count(Shipment.id)).where(Shipment.is_outgoing_delivery, Shipment.status != "delivered")) or 0,
            "completed_deliveries": db.scalar(select(func.count(Shipment.id)).where(Shipment.is_outgoing_delivery, Shipment.status == "delivered")) or 0,
            "delayed_deliveries": db.scalar(select(func.count(Shipment.id)).where(Shipment.is_outgoing_delivery, Shipment.status == "delayed")) or 0,
            "low_stock_products": sum(1 for item in inventory if item.current_stock <= item.safety_stock),
            "high_risk_products": sum(1 for report in reports if report["urgency"] == "high"),
            "products_requiring_restock": sum(1 for report in reports if report["recommended_restock_quantity"] > 0)}
