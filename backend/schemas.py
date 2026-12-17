from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class ShipmentStatus(str, Enum):
    pending = "pending"
    packed = "packed"
    dispatched = "dispatched"
    in_transit = "in_transit"
    out_for_delivery = "out_for_delivery"
    delivered = "delivered"
    delayed = "delayed"
    missing = "missing"


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class UTCModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    @field_serializer("expected_delivery", "created_at", "updated_at", "timestamp", check_fields=False)
    def serialize_datetime(self, value: datetime) -> str:
        return as_utc(value).isoformat().replace("+00:00", "Z")


class ShipmentCreate(BaseModel):
    product_name: str = Field(min_length=1, max_length=255)
    quantity: int = Field(gt=0)
    origin: str = Field(min_length=1, max_length=255)
    destination: str = Field(min_length=1, max_length=255)
    expected_delivery: datetime
    supplier_name: str | None = Field(default=None, max_length=255)
    inventory_item_id: int | None = None
    is_inbound_replenishment: bool = False
    current_location: str | None = Field(default=None, max_length=255)
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("product_name", "origin", "destination")
    @classmethod
    def non_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value

    @field_validator("expected_delivery")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("expected_delivery must include a timezone (for example, Z)")
        return as_utc(value)

    @field_validator("supplier_name")
    @classmethod
    def supplier_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("supplier_name must not be blank")
        return value


class ShipmentUpdate(BaseModel):
    status: ShipmentStatus
    current_location: str = Field(min_length=1, max_length=255)
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("current_location")
    @classmethod
    def location_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


class ShipmentRead(UTCModel):
    id: int
    tracking_id: str
    product_name: str
    quantity: int
    origin: str
    destination: str
    current_location: str
    status: ShipmentStatus
    expected_delivery: datetime
    created_at: datetime
    updated_at: datetime
    inventory_item_id: int | None = None
    is_inbound_replenishment: bool = False
    supplier_name: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    resolved_location: str | None = None
    location_source: str | None = None


class TrackingEventRead(UTCModel):
    id: int
    shipment_id: int
    status: ShipmentStatus
    location: str
    note: str | None
    timestamp: datetime
    latitude: float | None = None
    longitude: float | None = None
    resolved_location: str | None = None
    location_source: str | None = None


class DashboardRead(BaseModel):
    total: int
    pending: int
    packed: int
    dispatched: int
    in_transit: int
    out_for_delivery: int
    delivered: int
    delayed: int
    missing: int
    overdue: int


class InventoryCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    product_name: str = Field(min_length=1, max_length=255)
    warehouse_location: str = Field(min_length=1, max_length=255)
    current_stock: int = Field(ge=0)
    safety_stock: int = Field(ge=0)
    lead_time_days: int = Field(ge=1, le=365)
    manual_daily_demand: float | None = Field(default=None, ge=0)


class InventoryRead(UTCModel):
    id: int
    sku: str
    product_name: str
    warehouse_location: str
    current_stock: int
    safety_stock: int
    lead_time_days: int
    manual_daily_demand: float | None
    created_at: datetime
    updated_at: datetime


class MovementCreate(BaseModel):
    quantity: int = Field(gt=0)
    note: str | None = Field(default=None, max_length=2000)


class MovementRead(UTCModel):
    id: int
    inventory_item_id: int
    movement_type: str
    quantity: int
    shipment_id: int | None
    timestamp: datetime
    note: str | None


class RestockCreate(BaseModel):
    quantity: int = Field(gt=0)
    expected_delivery: datetime
    origin: str = Field(min_length=1, max_length=255)
    destination: str = Field(min_length=1, max_length=255)
    confirmed: bool
