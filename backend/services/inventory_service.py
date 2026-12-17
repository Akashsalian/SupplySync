from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from math import ceil

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import InventoryItem, InventoryMovement, Shipment


def movement(db: Session, item: InventoryItem, kind: str, quantity: int, note: str | None = None, shipment_id: int | None = None) -> InventoryMovement:
    if kind == "consumption" and item.current_stock < quantity:
        raise ValueError("Consumption would make physical stock negative")
    try:
        item.current_stock += quantity if kind != "consumption" else -quantity
        record = InventoryMovement(inventory_item_id=item.id, movement_type=kind, quantity=quantity, shipment_id=shipment_id, note=note)
        db.add(record); db.commit(); db.refresh(item); db.refresh(record)
        return record
    except Exception:
        db.rollback(); raise


def demand_by_day(db: Session, item_id: int) -> list[dict]:
    records = db.scalars(select(InventoryMovement).where(InventoryMovement.inventory_item_id == item_id, InventoryMovement.movement_type == "consumption").order_by(InventoryMovement.timestamp)).all()
    totals: dict[date, int] = defaultdict(int)
    for record in records:
        # UTC calendar dates are the documented aggregation convention.
        stamp = record.timestamp.replace(tzinfo=timezone.utc) if record.timestamp.tzinfo is None else record.timestamp.astimezone(timezone.utc)
        totals[stamp.date()] += record.quantity
    return [{"date": day.isoformat(), "quantity": quantity} for day, quantity in sorted(totals.items())]


def forecast(db: Session, item: InventoryItem, days: int = 7) -> dict:
    horizon = max(days, item.lead_time_days)
    demand = demand_by_day(db, item.id)
    observed = demand[-7:]
    observed_total = sum(row["quantity"] for row in observed)
    if observed:
        avg = observed_total / len(observed); source = "trailing 7 observed UTC consumption days" if len(observed) >= 7 else "insufficient history: available observed UTC consumption days"
    elif item.manual_daily_demand is not None:
        avg = item.manual_daily_demand; source = "manual estimated daily demand (no observed history)"
    else:
        avg = None; source = "insufficient data: no observed consumption or manual estimate"
    today = datetime.now(timezone.utc).date()
    arrivals = []
    for shipment in item.inbound_shipments:
        expected = shipment.expected_delivery.replace(tzinfo=timezone.utc) if shipment.expected_delivery.tzinfo is None else shipment.expected_delivery.astimezone(timezone.utc)
        if shipment.status not in {"delivered", "delayed", "missing"} and expected.date() >= today and expected.date() <= today + timedelta(days=item.lead_time_days):
            arrivals.append({"shipment_id": shipment.id, "tracking_id": shipment.tracking_id, "quantity": shipment.quantity, "date": expected.date().isoformat()})
    reliable = sum(row["quantity"] for row in arrivals)
    reorder = None if avg is None else avg * item.lead_time_days + item.safety_stock
    recommendation = 0 if reorder is None else max(0, ceil(reorder - item.current_stock - reliable))
    projected, stock = [], float(item.current_stock)
    shortage = breach = None
    for offset in range(1, horizon + 1):
        day = today + timedelta(days=offset)
        inbound = sum(row["quantity"] for row in arrivals if row["date"] == day.isoformat())
        # Arrival is applied before that UTC day's forecast consumption.
        stock += inbound
        if avg is not None: stock -= avg
        if breach is None and avg is not None and stock < item.safety_stock: breach = day.isoformat()
        if shortage is None and avg is not None and stock < 0: shortage = day.isoformat()
        projected.append({"date": day.isoformat(), "projected_stock": round(stock, 2), "forecast_demand": avg, "incoming_quantity": inbound, "safety_stock": item.safety_stock})
    if avg is None: risk, explanation = "insufficient_data", source
    elif item.current_stock <= 0 or (shortage and date.fromisoformat(shortage) <= today + timedelta(days=item.lead_time_days)): risk, explanation = "critical", "Shortage is predicted before or during normal replenishment lead time; expedite replenishment."
    elif breach or recommendation > 0: risk, explanation = "warning", "Projected inventory reaches safety-stock risk; create a replenishment shipment."
    else: risk, explanation = "healthy", "Stock and reliable inbound replenishment cover the selected forecast horizon."
    coverage = None if avg is None or avg == 0 else round(item.current_stock / avg, 2)
    return {"inventory_item_id": item.id, "average_daily_demand": avg, "demand_source": source, "current_available_inventory": item.current_stock, "safety_stock": item.safety_stock, "lead_time_days": item.lead_time_days, "reorder_point": None if reorder is None else round(reorder, 2), "stock_coverage_days": coverage, "first_predicted_shortage_date": shortage, "first_safety_stock_breach_date": breach, "reliable_incoming_quantity": reliable, "reliable_incoming_shipments": arrivals, "recommended_restock_quantity": recommendation, "urgency": risk, "explanation": explanation, "projected_daily_inventory": projected, "historical_demand": demand}
