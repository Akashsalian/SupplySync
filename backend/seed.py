"""Optional fictional demo data. Run: python seed.py"""
from datetime import datetime, timedelta, timezone

from database import Base, SessionLocal, engine
from models import Shipment, TrackingEvent

Base.metadata.create_all(bind=engine)

samples = [
    ("Fictional A4 Paper Reams", 100, "Bengaluru", "Mysuru", "Mandya", "in_transit", 1),
    ("Fictional Printer Paper", 50, "Pune", "Mumbai", "Pune Warehouse", "packed", 2),
    ("Fictional Cardstock", 25, "Chennai", "Coimbatore", "Chennai", "pending", -1),
]


def main() -> None:
    db = SessionLocal()
    try:
        if db.query(Shipment).count():
            print("Database already contains shipments; no sample data added.")
            return
        for index, (product, quantity, origin, destination, location, shipment_status, hours) in enumerate(samples, start=1):
            shipment = Shipment(
                tracking_id=f"SHP-{1000 + index}", product_name=product, quantity=quantity,
                origin=origin, destination=destination, current_location=location, status=shipment_status,
                expected_delivery=datetime.now(timezone.utc) + timedelta(hours=hours),
            )
            db.add(shipment)
            db.flush()
            db.add(TrackingEvent(shipment_id=shipment.id, status=shipment_status, location=location, note="Fictional sample shipment"))
        db.commit()
        print("Added fictional SupplySync sample shipments.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
