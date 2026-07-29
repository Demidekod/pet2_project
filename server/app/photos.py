from fastapi import APIRouter, Depends, HTTPException, Header, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import os
import shutil
from datetime import datetime

from app.database import get_db, get_alarm, add_photo, get_photos

router = APIRouter(prefix="/api/v1", tags=["photos"])

PHOTO_DIR = os.getenv('PHOTO_DIR', '/app/photos')
MAX_FILE_SIZE = int(os.getenv('MAX_FILE_SIZE', '10485760'))  # 10MB
ALLOWED_TYPES = {'image/jpeg', 'image/png'}

os.makedirs(PHOTO_DIR, exist_ok=True)


class PhotoUploadResponse(BaseModel):
    success: bool
    message: Optional[str] = None
    photos: Optional[List[dict]] = None


def verify_device_token(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(401, "Missing or invalid authorization header")
    token = authorization[7:]
    if not token:
        raise HTTPException(401, "Invalid token")
    return token


@router.post("/photos/upload", response_model=PhotoUploadResponse)
async def upload_photos(
    alarm_id: int = Form(...),
    device_id: str = Form(...),
    photos: List[UploadFile] = File(...),
    token: str = Depends(verify_device_token),
    db: Session = Depends(get_db)
):
    alarm = get_alarm(db, alarm_id)
    if not alarm:
        raise HTTPException(404, "Alarm not found")

    if alarm.device_id != device_id:
        raise HTTPException(403, "Device mismatch")

    saved_photos = []
    for photo in photos:
        # Validate
        if photo.content_type not in ALLOWED_TYPES:
            continue

        content = await photo.read()
        if len(content) > MAX_FILE_SIZE:
            continue

        # Safe filename
        ext = '.jpg' if photo.content_type == 'image/jpeg' else '.png'
        safe_name = f"{alarm_id}_{len(saved_photos)+1}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}{ext}"
        file_path = os.path.join(PHOTO_DIR, safe_name)

        # Save
        with open(file_path, 'wb') as f:
            f.write(content)

        # Database
        saved = add_photo(db, alarm_id, safe_name, file_path, len(content))
        saved_photos.append({
            "id": saved.id,
            "filename": saved.filename,
            "size": saved.size
        })

    if not saved_photos:
        raise HTTPException(400, "No valid photos uploaded")

    return PhotoUploadResponse(
        success=True,
        message=f"Uploaded {len(saved_photos)} photos",
        photos=saved_photos
    )


@router.get("/photos/{alarm_id}")
async def get_photos(
    alarm_id: int,
    token: str = Depends(verify_device_token),
    db: Session = Depends(get_db)
):
    alarm = get_alarm(db, alarm_id)
    if not alarm:
        raise HTTPException(404, "Alarm not found")

    photos = get_photos(db, alarm_id)
    return [
        {
            "id": p.id,
            "filename": p.filename,
            "timestamp": p.timestamp,
            "size": p.size
        }
        for p in photos
    ]


@router.get("/photo/{photo_id}")
async def serve_photo(
    photo_id: int,
    token: str = Depends(verify_device_token),
    db: Session = Depends(get_db)
):
    from app.database import Photo
    photo = db.query(Photo).filter(Photo.id == photo_id).first()
    if not photo:
        raise HTTPException(404, "Photo not found")

    if not os.path.exists(photo.path):
        raise HTTPException(404, "Photo file not found")

    return FileResponse(photo.path, media_type="image/jpeg")