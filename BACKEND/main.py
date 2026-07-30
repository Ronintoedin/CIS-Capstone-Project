from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated
from dataclasses import asdict

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .scanner.scan import discover
from  .backend import check_os_support
from . import models
from .models import AlertType
from .database import Base, engine, SessionLocal

import logging

logger = logging.getLogger(__name__)


ROOT_DIR = Path(__file__).resolve().parent.parent

#_Pydantic_Models_____________________________________________________________________________________________________________________________________________________________________________

class DeviceInput(BaseModel):
    hostname: str | None = None
    ip_address: str
    mac_address: str
    os_name: str | None = None
    os_version: str | None = None
    architecture: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    serial_number: str | None = None
    form_factor: str | None = None
    hdd_capacity_gb: float | None = None
    hdd_available_gb: float | None = None
    cpu_percent: float | None = Field(default=None, ge=0, le=100)
    memory_percent: float | None = Field(default=None, ge=0, le=100)
    is_managed: bool = False

# Inherits the properties of DeviceBase; keeping this in case I want to add fields such as API token
class DeviceCreate(DeviceInput):
    response_time_ms: float | None = Field(default=None, ge=0)

# Contains complete record of device data; including DB generated fields
class DeviceResponse(DeviceInput):
    id: int
    first_seen: datetime
    last_seen: datetime
    status: StatusResponse | None = None
    tags: list[TagResponse] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)

class HeartbeatInput(DeviceInput):
    response_time_ms: float | None = Field(default=None, ge=0)

class StatusResponse(BaseModel):
    is_online: bool
    response_time_ms: float | None
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class AlertResponse(BaseModel):
    id: int
    device_id: int
    alert_type: models.AlertType
    message: str
    acknowledged: bool
    sent_at: datetime
    resolved_at: datetime | None
    model_config = ConfigDict(from_attributes=True)

class DashboardResponse(BaseModel):
    total_devices: int
    online_devices: int
    managed_devices: int
    active_alerts: int


class TagInput(BaseModel):
    tag_name: str = Field(min_length=1, max_length=100)
    color_hex: str = Field(default="#6D5EF9", pattern=r"^#[0-9A-Fa-f]{6}$")

class TagResponse(BaseModel):
    id: int
    tag_name: str
    color_hex: str
    model_config = ConfigDict(from_attributes=True)

class MessageResponse(BaseModel):
    message: str


#_FastAPI_Endpoints__________________________________________________________________________________________________________________________________________________________________________

def get_db():
    db = SessionLocal()
    try: 
        yield db
    finally:
        db.close()


DbDependency = Annotated[Session, Depends(get_db)]


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    add_base_roles()
    monitor = asyncio.create_task(_offline_monitor())
    try:
        yield
    finally:
        monitor.cancel()
        try:
            await monitor
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="ComplianceGrid API",
    version="1.0.0",
    description="IT asset inventory, availability, and compliance monitoring.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


app.mount("/static", StaticFiles(directory=ROOT_DIR), name="static")


def add_base_roles() -> None:
    with Session(engine) as session:
        existing = session.scalar(
            select(models.Role).where(
                models.Role.role_name == models.RoleType.ADMINISTRATOR
            )
        )

        if existing is None:
            session.add_all([
                models.Role(role_name=models.RoleType.ADMINISTRATOR),
                models.Role(role_name=models.RoleType.VIEWER),
            ])
            session.commit()


def _normalize_mac(value: str) -> str:
    return value.strip().lower().replace("-", ":")


def _device_query():
    return select(models.Device).options(
        selectinload(models.Device.status), selectinload(models.Device.tags)
    )

def _get_device(db: Session, device_id: int) -> models.Device:
    device = db.scalar(_device_query().where(models.Device.id == device_id))
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


def _upsert_device(db: Session, payload: DeviceInput) -> models.Device:
    values = payload.model_dump()
    values["mac_address"] = _normalize_mac(values["mac_address"])
    device = db.scalar(
        select(models.Device).where(
            models.Device.mac_address == values["mac_address"]
        )
    )
    if device:
        for key, value in values.items():
            if value is not None:
                setattr(device, key, value)
        device.last_seen = datetime.now(timezone.utc)
    else:
        device = models.Device(**values)
        db.add(device)
    db.flush()
    return device


def _set_status(
    db: Session,
    device: models.Device,
    is_online: bool,
    response_time_ms: float | None,
) -> None:
    previous = device.status.is_online if device.status else None
    if not device.status:
        device.status = models.DeviceStatus(
            is_online=is_online, response_time_ms=response_time_ms
        )
    else:
        device.status.is_online = is_online
        device.status.response_time_ms = response_time_ms
        device.status.updated_at = datetime.now(timezone.utc)

    db.add(
        models.PingHistory(
            device_id=device.id,
            is_online=is_online,
            response_time_ms=response_time_ms,
        )
    )
    if previous is not None and previous != is_online:
        alert_type = (
            models.AlertType.DEVICE_UP
            if is_online
            else models.AlertType.DEVICE_DOWN
        )
        db.add(
            models.Alert(
                device_id=device.id,
                alert_type=alert_type,
                message=f"{device.hostname or device.ip_address} is now "
                f"{'online' if is_online else 'offline'}.",
            )
        )


def _add_metric_alerts(db: Session, device: models.Device) -> None:
    checks = [
        (device.cpu_percent, 90, models.AlertType.HIGH_CPU, "CPU usage"),
        (device.memory_percent, 90, models.AlertType.HIGH_RAM, "Memory usage"),
    ]
    if device.hdd_capacity_gb and device.hdd_available_gb is not None:
        free_percent = device.hdd_available_gb / device.hdd_capacity_gb * 100
        checks.append((100 - free_percent, 90, models.AlertType.LOW_DISK, "Disk usage"))

    for value, threshold, alert_type, label in checks:
        active = db.scalar(
            select(models.Alert).where(
                models.Alert.device_id == device.id,
                models.Alert.alert_type == alert_type,
                models.Alert.resolved_at.is_(None),
            )
        )
        if value is not None and value >= threshold and not active:
            db.add(
                models.Alert(
                    device_id=device.id,
                    alert_type=alert_type,
                    message=f"{label} is {value:.1f}% on {device.hostname or device.ip_address}.",
                )
            )
        elif (value is None or value < threshold) and active:
            active.resolved_at = datetime.now(timezone.utc)


async def _offline_monitor() -> None:
    """Mark managed devices offline when their heartbeat becomes stale."""
    timeout_seconds = int(os.getenv("DEVICE_OFFLINE_AFTER", "900"))
    while True:
        await asyncio.sleep(60)
        cutoff = datetime.now(timezone.utc) - timedelta(
            seconds=timeout_seconds
        )
        with SessionLocal() as db:
            stale = db.scalars(
                select(models.Device)
                .join(models.DeviceStatus)
                .options(selectinload(models.Device.status))
                .where(
                    models.Device.is_managed.is_(True),
                    models.Device.last_seen < cutoff,
                    models.DeviceStatus.is_online.is_(True),
                )
            )
            for device in stale:
                _set_status(db, device, False, None)
            db.commit()


def _run_discovery() -> None:
    entries = discover()
    with SessionLocal() as db:
        for entry in entries:
            if not entry.mac_address:
                continue
            device = _upsert_device(db, DeviceInput(**asdict(entry)))
            _set_status(db, device, True, entry.response_time_ms)
        db.commit()


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(ROOT_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "ComplianceGrid"}


@app.get("/api/dashboard", response_model=DashboardResponse)
def dashboard_stats(db: DbDependency):
    return DashboardResponse(
        total_devices=db.scalar(select(func.count(models.Device.id))) or 0,
        online_devices=db.scalar(
            select(func.count(models.DeviceStatus.id)).where(
                models.DeviceStatus.is_online.is_(True)
            )
        )
        or 0,
        managed_devices=db.scalar(
            select(func.count(models.Device.id)).where(
                models.Device.is_managed.is_(True)
            )
        )
        or 0,
        active_alerts=db.scalar(
            select(func.count(models.Alert.id)).where(
                models.Alert.resolved_at.is_(None),
                models.Alert.acknowledged.is_(False),
            )
        )
        or 0,
    )


@app.get("/api/devices", response_model=list[DeviceResponse])
def list_devices(
    db: DbDependency,
    search: str | None = None,
    managed: bool | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
):
    query = _device_query().order_by(models.Device.last_seen.desc()).limit(limit)
    if search:
        term = f"%{search}%"
        query = query.where(
            or_(
                models.Device.hostname.ilike(term),
                models.Device.ip_address.ilike(term),
                models.Device.mac_address.ilike(term),
                models.Device.os_name.ilike(term),
            )
        )
    if managed is not None:
        query = query.where(models.Device.is_managed == managed)
    return list(db.scalars(query).unique())


@app.get("/api/devices/{device_id}", response_model=DeviceResponse)
def get_device(device_id: int, db: DbDependency):
    return _get_device(db, device_id)


@app.post(
    "/api/devices", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED
)
def create_device(payload: DeviceInput, db: DbDependency):
    mac = _normalize_mac(payload.mac_address)
    if db.scalar(select(models.Device.id).where(models.Device.mac_address == mac)):
        raise HTTPException(status_code=409, detail="MAC address already exists")
    try:
        device = _upsert_device(db, payload)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Device already exists") from exc
    return _get_device(db, device.id)


@app.put("/api/devices/{device_id}", response_model=DeviceResponse)
def update_device(device_id: int, payload: DeviceInput, db: DbDependency):
    device = _get_device(db, device_id)
    values = payload.model_dump()
    values["mac_address"] = _normalize_mac(values["mac_address"])
    for key, value in values.items():
        setattr(device, key, value)
    device.last_seen = datetime.now(timezone.utc)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="MAC address already exists") from exc
    return _get_device(db, device_id)


@app.delete("/api/devices/{device_id}", response_model=MessageResponse)
def delete_device(device_id: int, db: DbDependency):
    device = _get_device(db, device_id)
    db.delete(device)
    db.commit()
    return {"message": "Device deleted"}


@app.post("/api/heartbeat", response_model=DeviceResponse)
def heartbeat(payload: HeartbeatInput, db: DbDependency):
    device = _upsert_device(db, DeviceInput(**payload.model_dump()))
    _set_status(db, device, True, payload.response_time_ms)
    _add_metric_alerts(db, device)
    db.commit()
    return _get_device(db, device.id)


@app.post("/api/discovery", status_code=status.HTTP_202_ACCEPTED)
def start_discovery(background_tasks: BackgroundTasks):
    background_tasks.add_task(_run_discovery)
    return {"message": "Network discovery started"}


@app.get("/api/devices/{device_id}/compliance")
def device_compliance(device_id: int, db: DbDependency):
    device = _get_device(db, device_id)
    if not device.os_name or not device.os_version:
        raise HTTPException(status_code=422, detail="Device OS information is incomplete")
    result = check_os_support(device.os_name, device.os_version)
    if result.get("supported") is False:
        existing = db.scalar(
            select(models.Alert).where(
                models.Alert.device_id == device.id,
                models.Alert.alert_type == models.AlertType.OUTDATED_OS,
                models.Alert.resolved_at.is_(None),
            )
        )
        if not existing:
            db.add(
                models.Alert(
                    device_id=device.id,
                    alert_type=models.AlertType.OUTDATED_OS,
                    message=f"{device.os_name} {device.os_version} is end of life.",
                )
            )
            db.commit()
    return result


@app.get("/api/alerts", response_model=list[AlertResponse])
def list_alerts(db: DbDependency, active_only: bool = True):
    query = select(models.Alert).order_by(models.Alert.sent_at.desc())
    if active_only:
        query = query.where(models.Alert.resolved_at.is_(None))
    return list(db.scalars(query))


@app.patch("/api/alerts/{alert_id}/acknowledge", response_model=AlertResponse)
def acknowledge_alert(alert_id: int, db: DbDependency):
    alert = db.get(models.Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.acknowledged = True
    db.commit()
    db.refresh(alert)
    return alert


@app.post("/api/tags", response_model=TagResponse, status_code=201)
def create_tag(payload: TagInput, db: DbDependency):
    tag = models.Tag(**payload.model_dump())
    db.add(tag)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Tag already exists") from exc
    db.refresh(tag)
    return tag


@app.get("/api/tags", response_model=list[TagResponse])
def list_tags(db: DbDependency):
    return list(db.scalars(select(models.Tag).order_by(models.Tag.tag_name)))


@app.delete("/api/tags/{tag_id}", response_model=MessageResponse)
def delete_tag(tag_id: int, db: DbDependency):
    tag = db.get(models.Tag, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    db.delete(tag)
    db.commit()
    return {"message": "Tag deleted"}


@app.post("/api/devices/{device_id}/tags/{tag_id}", response_model=DeviceResponse)
def tag_device(device_id: int, tag_id: int, db: DbDependency):
    device = _get_device(db, device_id)
    tag = db.get(models.Tag, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    if tag not in device.tags:
        device.tags.append(tag)
        db.commit()
    return _get_device(db, device_id)


@app.delete(
    "/api/devices/{device_id}/tags/{tag_id}", response_model=DeviceResponse
)
def untag_device(device_id: int, tag_id: int, db: DbDependency):
    device = _get_device(db, device_id)
    tag = db.get(models.Tag, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    if tag in device.tags:
        device.tags.remove(tag)
        db.commit()
    return _get_device(db, device_id)


# Compatibility endpoint retained for the original prototype.
app.add_api_route(
    "/devices/",
    create_device,
    methods=["POST"],
    response_model=DeviceResponse,
    status_code=201,
    include_in_schema=False,
)
