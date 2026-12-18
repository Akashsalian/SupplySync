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
    if len(observed) >= 7:
        # Seven distinct daily records are required before switching from the
        # manager's baseline to the seven-day simple moving average.
        avg = observed_total / 7; source = "seven-day simple moving average"
    elif item.average_daily_sales is not None:
        avg = item.average_daily_sales; source = "manager average daily sales baseline"
    elif item.manual_daily_demand is not None:
        avg = item.manual_daily_demand; source = "manager manual daily demand baseline"
    else:
        avg = None; source = "insufficient data: no observed consumption or manual estimate"
    today = datetime.now(timezone.utc).date()
    arrivals = []
    for shipment in item.inbound_shipments:
        # InventoryItem's historical relationship includes outgoing deliveries
        # through the same foreign key; only reliable inbound replenishments
        # can increase the projected available stock.
        if not shipment.is_inbound_replenishment:
            continue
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
    elif item.current_stock <= 0 or (shortage and date.fromisoformat(shortage) <= today + timedelta(days=item.lead_time_days)): risk, explanation = "high", "Stock is expected to run out on or before replenishment can arrive."
    elif breach or recommendation > 0: risk, explanation = "medium", "Stock lasts through lead time but is expected to breach safety stock."
    else: risk, explanation = "low", "Stock covers expected lead-time demand and safety stock."
    coverage = None if avg is None or avg == 0 else round(item.current_stock / avg, 2)
    original_stock = item.initial_stock if item.initial_stock is not None else item.current_stock
    original_coverage = None if avg is None or avg == 0 else round(original_stock / avg, 2)
    today_purchases = sum(row["quantity"] for row in demand if row["date"] == today.isoformat())
    return {"inventory_item_id": item.id, "average_daily_demand": avg, "demand_source": source, "current_available_inventory": item.current_stock, "original_stock_quantity": original_stock, "todays_customer_purchases": today_purchases, "original_stockout_date": None if original_coverage is None else (today + timedelta(days=original_coverage)).isoformat(), "updated_stockout_date": None if coverage is None else (today + timedelta(days=coverage)).isoformat(), "days_of_stock_lost": None if original_coverage is None or coverage is None else round(max(0, original_coverage-coverage), 2), "safety_stock": item.safety_stock, "lead_time_days": item.lead_time_days, "reorder_point": None if reorder is None else round(reorder, 2), "stock_coverage_days": coverage, "first_predicted_shortage_date": shortage, "first_safety_stock_breach_date": breach, "reliable_incoming_quantity": reliable, "reliable_incoming_shipments": arrivals, "recommended_restock_quantity": recommendation, "urgency": risk, "explanation": explanation, "projected_daily_inventory": projected, "historical_demand": demand}
