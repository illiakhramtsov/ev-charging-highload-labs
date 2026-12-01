import asyncio
import math
import time
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.cache import cache
from app.config import settings
from app.database import check_db_health, get_db
from app.models import BillingRecord, ChargingSession, Connector, Station
from app.schemas import (
    BillingResponse,
    SessionResponse,
    SessionStartRequest,
    SessionStopResponse,
    StationCreate,
    StationResponse,
    StationStatusUpdate,
    TelemetryUpdateRequest,
)

app = FastAPI(
    title="EV Charging Network Platform API",
    description="Розподілена stateless-платформа управління мережею зарядних станцій для електромобілів (Labs 1-5)",
    version="5.0.0",
)


@app.middleware("http")
async def instance_and_timing_middleware(request: Request, call_next):
    start_time = time.perf_counter()

    # Optional artificial delay for Lab 3 asymmetric latency experiments
    if settings.ARTIFICIAL_DELAY_MS > 0 and request.url.path != "/health":
        await asyncio.sleep(settings.ARTIFICIAL_DELAY_MS / 1000.0)

    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start_time) * 1000.0

    response.headers["X-Instance-ID"] = settings.INSTANCE_ID
    response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_, exc: IntegrityError):
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "Database integrity conflict. Check resource state or unique constraints."},
    )


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(a))


@app.get("/health", tags=["System"])
def health_check():
    db_ok = check_db_health()
    redis_status = cache.is_healthy()
    payload = {
        "status": "ok" if db_ok else "unhealthy",
        "instance_id": settings.INSTANCE_ID,
        "database": "connected" if db_ok else "disconnected",
        "redis": redis_status,
    }
    if not db_ok:
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=payload)
    return payload


@app.post(
    "/api/v1/stations",
    response_model=StationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Stations"],
)
def create_station(payload: StationCreate, db: Session = Depends(get_db)):
    station = Station(
        name=payload.name,
        address=payload.address,
        latitude=payload.latitude,
        longitude=payload.longitude,
        status=payload.status,
    )
    for conn in payload.connectors:
        station.connectors.append(
            Connector(
                connector_type=conn.connector_type,
                max_power_kw=conn.max_power_kw,
                price_per_kwh=conn.price_per_kwh,
            )
        )
    db.add(station)
    db.commit()
    db.refresh(station)
    cache.invalidate_station(station.id)
    return station


@app.get("/api/v1/stations", response_model=list[StationResponse], tags=["Stations"])
def list_stations(
    response: Response,
    station_status: str | None = Query(None, alias="status"),
    connector_type: str | None = Query(None),
    lat: float | None = Query(None, ge=-90.0, le=90.0),
    lon: float | None = Query(None, ge=-180.0, le=180.0),
    radius_km: float | None = Query(None, gt=0),
    db: Session = Depends(get_db),
):
    cache_key = cache.station_list_key(station_status, connector_type, lat, lon, radius_km)
    cached_data, cache_status = cache.get_json(cache_key)
    response.headers["X-Cache"] = cache_status

    if cached_data is not None:
        return cached_data

    query = db.query(Station).options(joinedload(Station.connectors))

    if station_status:
        query = query.filter(Station.status == station_status.upper())

    stations = query.all()

    if connector_type:
        ct = connector_type.upper()
        stations = [s for s in stations if any(c.connector_type == ct for c in s.connectors)]

    if lat is not None and lon is not None and radius_km is not None:
        stations = [
            s for s in stations if haversine_km(lat, lon, s.latitude, s.longitude) <= radius_km
        ]

    serialized = [StationResponse.model_validate(s).model_dump(mode="json") for s in stations]
    if cache_status == "MISS":
        cache.set_json(cache_key, serialized)
    return serialized


@app.get("/api/v1/stations/{station_id}", response_model=StationResponse, tags=["Stations"])
def get_station(station_id: int, response: Response, db: Session = Depends(get_db)):
    cache_key = cache.station_item_key(station_id)
    cached_data, cache_status = cache.get_json(cache_key)
    response.headers["X-Cache"] = cache_status

    if cached_data is not None:
        return cached_data

    station = (
        db.query(Station)
        .options(joinedload(Station.connectors))
        .filter(Station.id == station_id)
        .first()
    )
    if not station:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found")

    serialized = StationResponse.model_validate(station).model_dump(mode="json")
    if cache_status == "MISS":
        cache.set_json(cache_key, serialized)
    return serialized


@app.patch("/api/v1/stations/{station_id}/status", response_model=StationResponse, tags=["Stations"])
def update_station_status(
    station_id: int,
    payload: StationStatusUpdate,
    db: Session = Depends(get_db),
):
    station = (
        db.query(Station)
        .options(joinedload(Station.connectors))
        .filter(Station.id == station_id)
        .first()
    )
    if not station:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found")

    station.status = payload.status
    db.commit()
    db.refresh(station)
    cache.invalidate_station(station.id)
    return station


@app.post(
    "/api/v1/sessions/start",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Sessions"],
)
def start_session(payload: SessionStartRequest, db: Session = Depends(get_db)):
    connector = (
        db.query(Connector)
        .filter(Connector.id == payload.connector_id)
        .with_for_update()
        .first()
    )
    if not connector:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connector not found")

    if connector.station.status != "ONLINE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Station is not ONLINE (current status: {connector.station.status})",
        )

    if connector.status != "AVAILABLE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Connector is not AVAILABLE (current status: {connector.status})",
        )

    connector.status = "CHARGING"
    session = ChargingSession(
        connector_id=connector.id,
        user_id=payload.user_id,
        status="ACTIVE",
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    cache.invalidate_station(connector.station_id)
    return session


@app.post("/api/v1/sessions/{session_id}/telemetry", response_model=SessionResponse, tags=["Sessions"])
def update_telemetry(
    session_id: int,
    payload: TelemetryUpdateRequest,
    db: Session = Depends(get_db),
):
    session = (
        db.query(ChargingSession)
        .filter(ChargingSession.id == session_id)
        .with_for_update()
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    if session.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot update telemetry for session with status {session.status}",
        )

    if payload.energy_kwh < session.energy_kwh:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reported energy_kwh cannot be less than previously recorded value",
        )

    if payload.current_power_kw > session.connector.max_power_kw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Power exceeds connector limit ({session.connector.max_power_kw} kW)",
        )

    session.energy_kwh = payload.energy_kwh
    session.current_power_kw = payload.current_power_kw
    db.commit()
    db.refresh(session)
    return session


@app.post("/api/v1/sessions/{session_id}/stop", response_model=SessionStopResponse, tags=["Sessions"])
def stop_session(session_id: int, db: Session = Depends(get_db)):
    session = (
        db.query(ChargingSession)
        .filter(ChargingSession.id == session_id)
        .with_for_update()
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    if session.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Session is already {session.status}",
        )

    connector = (
        db.query(Connector)
        .filter(Connector.id == session.connector_id)
        .with_for_update()
        .first()
    )

    session.status = "COMPLETED"
    session.current_power_kw = Decimal("0.00")
    session.ended_at = datetime.now(timezone.utc)
    connector.status = "AVAILABLE"

    total_amount = (session.energy_kwh * connector.price_per_kwh).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    billing = BillingRecord(
        session_id=session.id,
        total_amount=total_amount,
        currency="UAH",
        payment_status="PENDING",
    )
    db.add(billing)
    db.commit()
    db.refresh(session)
    db.refresh(billing)
    cache.invalidate_station(connector.station_id)

    return SessionStopResponse(session=session, billing=billing)


@app.get("/api/v1/sessions/{session_id}/billing", response_model=BillingResponse, tags=["Billing"])
def get_billing(session_id: int, db: Session = Depends(get_db)):
    billing = db.query(BillingRecord).filter(BillingRecord.session_id == session_id).first()
    if not billing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Billing record not found for this session",
        )
    return billing
