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


class TrackingEventRead(UTCModel):
    id: int
    shipment_id: int
    status: ShipmentStatus
    location: str
    note: str | None
    timestamp: datetime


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
