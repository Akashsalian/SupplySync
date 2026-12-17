from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database import get_db
from models import Shipment
from schemas import DashboardRead, ShipmentStatus

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardRead)
def dashboard(db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Shipment.status, func.count(Shipment.id)).group_by(Shipment.status)).all())
    total = sum(counts.values())
    overdue = db.scalar(select(func.count(Shipment.id)).where(
        Shipment.expected_delivery < datetime.now(timezone.utc), Shipment.status != ShipmentStatus.delivered.value
    )) or 0
    return {"total": total, **{item.value: counts.get(item.value, 0) for item in ShipmentStatus}, "overdue": overdue}
