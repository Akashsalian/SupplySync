"""Database configuration for SupplySync."""
import os

# Some managed Windows environments block optional native extension modules.
# SQLAlchemy supports a fully compatible pure-Python runtime for that case.
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT_RUNTIME", "1")

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./supplysync.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate_shipment_inventory_columns() -> None:
    """Small additive SQLite migration for databases created during Checkpoint 1."""
    if not DATABASE_URL.startswith("sqlite"):
        return
    columns = {column["name"] for column in inspect(engine).get_columns("shipments")}
    with engine.begin() as connection:
        if "inventory_item_id" not in columns:
            connection.execute(text("ALTER TABLE shipments ADD COLUMN inventory_item_id INTEGER"))
        if "is_inbound_replenishment" not in columns:
            connection.execute(text("ALTER TABLE shipments ADD COLUMN is_inbound_replenishment BOOLEAN NOT NULL DEFAULT 0"))
        if "supplier_name" not in columns:
            connection.execute(text("ALTER TABLE shipments ADD COLUMN supplier_name VARCHAR(255)"))
        for table, additions in {
            "shipments": {"latitude": "REAL", "longitude": "REAL", "resolved_location": "VARCHAR(255)", "location_source": "VARCHAR(32)"},
            "tracking_events": {"latitude": "REAL", "longitude": "REAL", "resolved_location": "VARCHAR(255)", "location_source": "VARCHAR(32)"},
        }.items():
            existing = {column["name"] for column in inspect(engine).get_columns(table)}
            for name, sql_type in additions.items():
                if name not in existing:
                    connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))
        inventory_columns = {column["name"] for column in inspect(engine).get_columns("inventory_items")}
        for name, sql_type in {"price_per_unit": "REAL NOT NULL DEFAULT 0", "initial_stock": "INTEGER", "average_daily_sales": "REAL"}.items():
            if name not in inventory_columns:
                connection.execute(text(f"ALTER TABLE inventory_items ADD COLUMN {name} {sql_type}"))
        shipment_columns = {column["name"] for column in inspect(engine).get_columns("shipments")}
        for name, sql_type in {"customer_name": "VARCHAR(255)", "delivery_person_name": "VARCHAR(255)", "customer_order_id": "INTEGER", "is_outgoing_delivery": "BOOLEAN NOT NULL DEFAULT 0"}.items():
            if name not in shipment_columns:
                connection.execute(text(f"ALTER TABLE shipments ADD COLUMN {name} {sql_type}"))
