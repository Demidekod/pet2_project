from fastapi import APIRouter, Depends, HTTPException, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import hashlib
import secrets

from app.database import get_db, create_alarm, get_alarm, get_alarms, update_alarm_status, get_device

router = APIRouter(prefix="/api/v1", tags=["alarms"])

security = HTTPBearer(auto_error=False)


class AlarmCreate(BaseModel):
    device_id: str
    event: str
    sound_level: float
    threshold: float
    timestamp: int
    app_version: Optional[str] = None


class AlarmResponse(BaseModel):
    alarm_id: int
    action: Optional[str] = None
    photo_count: Optional[int] = None
    photo_delay_ms: Optional[int] = None
    quality: Optional[int] = None


def verify_device_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if not credentials:
        raise HTTPException(401, "Missing authorization header")

    token = credentials.credentials
    # In production, verify against stored hash
    # For now, accept any non-empty token
    if not token:
        raise HTTPException(401, "Invalid token")
    return token


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("/alarms", response_model=AlarmResponse)
async def create_alarm(
    alarm: AlarmCreate,
    token: str = Depends(verify_device_token),
    db: Session = Depends(get_db)
):
    # Verify device exists or create
    device = get_device(db, alarm.device_id)
    if not device:
        # Auto-register device
        from app.database import Device
        device = Device(
            device_id=alarm.device_id,
            token_hash=hash_token(token)
        )
        db.add(device)
        db.commit()

    # Create alarm
    new_alarm = create_alarm(
        db,
        device_id=alarm.device_id,
        event=alarm.event,
        sound_level=alarm.sound_level,
        threshold=alarm.threshold,
        timestamp=alarm.timestamp
    )

    # Return command to take photos
    return AlarmResponse(
        alarm_id=new_alarm.id,
        action="TAKE_PHOTOS",
        photo_count=3,
        photo_delay_ms=1000,
        quality=80
    )


@router.get("/alarms")
async def list_alarms(
    limit: int = 50,
    offset: int = 0,
    token: str = Depends(verify_device_token),
    db: Session = Depends(get_db)
):
    alarms = get_alarms(db, limit, offset)
    return [
        {
            "id": a.id,
            "device_id": a.device_id,
            "event": a.event,
            "sound_level": a.sound_level,
            "threshold": a.threshold,
            "timestamp": a.timestamp,
            "status": a.status,
            "photo_count": a.photo_count
        }
        for a in alarms
    ]


@router.get("/alarms/{alarm_id}")
async def get_alarm_detail(
    alarm_id: int,
    token: str = Depends(verify_device_token),
    db: Session = Depends(get_db)
):
    alarm = get_alarm(db, alarm_id)
    if not alarm:
        raise HTTPException(404, "Alarm not found")

    from app.database import get_photos
    photos = get_photos(db, alarm_id)

    return {
        "id": alarm.id,
        "device_id": alarm.device_id,
        "event": alarm.event,
        "sound_level": alarm.sound_level,
        "threshold": alarm.threshold,
        "timestamp": alarm.timestamp,
        "status": alarm.status,
        "photo_count": alarm.photo_count,
        "photos": [
            {"id": p.id, "filename": p.filename, "size": p.size}
            for p in photos
        ]
    }