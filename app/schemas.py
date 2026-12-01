from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class ConnectorCreate(BaseModel):
    connector_type: Literal["TYPE2", "CCS2", "CHADEMO"]
    max_power_kw: Decimal = Field(..., gt=0, le=500)
    price_per_kwh: Decimal = Field(..., gt=0)


class ConnectorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int
    connector_type: str
    max_power_kw: Decimal
    price_per_kwh: Decimal
    status: str


class StationCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    address: str = Field(..., min_length=5, max_length=255)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    status: Literal["ONLINE", "OFFLINE", "MAINTENANCE"] = "ONLINE"
    connectors: list[ConnectorCreate] = Field(..., min_length=1)


class StationStatusUpdate(BaseModel):
    status: Literal["ONLINE", "OFFLINE", "MAINTENANCE"]


class StationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str
    latitude: float
    longitude: float
    status: str
    created_at: datetime
    connectors: list[ConnectorResponse]


class SessionStartRequest(BaseModel):
    connector_id: int = Field(..., gt=0)
    user_id: str = Field(..., min_length=1, max_length=64)


class TelemetryUpdateRequest(BaseModel):
    energy_kwh: Decimal = Field(..., ge=0)
    current_power_kw: Decimal = Field(..., ge=0)


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    connector_id: int
    user_id: str
    started_at: datetime
    ended_at: datetime | None
    energy_kwh: Decimal
    current_power_kw: Decimal
    status: str


class BillingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    total_amount: Decimal
    currency: str
    payment_status: str
    created_at: datetime


class SessionStopResponse(BaseModel):
    session: SessionResponse
    billing: BillingResponse
