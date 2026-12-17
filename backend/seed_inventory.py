"""Idempotent Checkpoint 2 demonstration data. Run with: python seed_inventory.py"""
from datetime import datetime, timedelta, timezone

from database import Base, SessionLocal, engine, migrate_shipment_inventory_columns
from models import InventoryItem, InventoryMovement, Shipment
from schemas import ShipmentCreate
from services.tracking_service import create_shipment


def main() -> None:
    Base.metadata.create_all(bind=engine); migrate_shipment_inventory_columns()
    db = SessionLocal()
    try:
        item = db.query(InventoryItem).filter_by(sku="DEMO-A4-PAPER").first()
        if not item:
            # Seven observed UTC consumption dates, ending at 100 boxes physical stock.
            item = InventoryItem(sku="DEMO-A4-PAPER", product_name="DEMO A4 Paper", warehouse_location="Bengaluru Warehouse", current_stock=380, safety_stock=20, lead_time_days=4)
            db.add(item); db.flush()
            for age in range(7, 0, -1):
                item.current_stock -= 40
                db.add(InventoryMovement(inventory_item_id=item.id, movement_type="consumption", quantity=40, timestamp=datetime.now(timezone.utc) - timedelta(days=age), note="Synthetic demo demand: 40 boxes/day"))
            db.commit(); db.refresh(item)
        existing = db.query(Shipment).filter_by(inventory_item_id=item.id, is_inbound_replenishment=True).first()
        if not existing:
            create_shipment(db, ShipmentCreate(product_name="DEMO A4 Paper", quantity=120, origin="Bengaluru Supplier", destination="Bengaluru Warehouse", expected_delivery=datetime.now(timezone.utc) + timedelta(days=2)), inventory_item_id=item.id, inbound=True)
        print("Checkpoint 2 demo data is ready. Existing records were preserved.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
