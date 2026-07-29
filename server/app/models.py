from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class AlarmEvent(BaseModel):
    device_id: str
    event: str
    sound_level: float
    threshold: float
    timestamp: int
    app_version: Optional[str] = None


class AlarmResponse(BaseModel):
    alarm_id: int
    action: str = "TAKE_PHOTOS"
    photo_count: int = 3
    photo_delay_ms: int = 1000
    quality: int = 80


class AlarmRecord(BaseModel):
    id: int
    device_id: str
    event: str
    sound_level: float
    threshold: float
    timestamp: int
    created_at: datetime
    status: str
    photo_count: int = 0


class PhotoRecord(BaseModel):
    id: int
    alarm_id: int
    filename: str
    path: str
    timestamp: int
    size: int


class HealthResponse(BaseModel):
    status: str = "healthy"
    timestamp: datetime


class ConfigUpdate(BaseModel):
    threshold_db: Optional[float] = None
    cooldown: Optional[int] = None
    photo_count: Optional[int] = None
    photo_delay_ms: Optional[int] = None
    quality: Optional[int] = None


class WSMessage(BaseModel):
    type: str
    alarm_id: Optional[int] = None
    photo_count: Optional[int] = None
    photo_delay_ms: Optional[int] = None
    quality: Optional[int] = None
    photo_index: Optional[int] = None
    size: Optional[int] = None
    sound_level_db: Optional[float] = None
    monitoring: Optional[bool] = None