from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from auth import get_admin_token, require_admin_token
from database import db

templates = Jinja2Templates(directory="templates")

router = APIRouter(prefix="", tags=["dashboard"])


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, token: str = Depends(get_admin_token)):
    return templates.TemplateResponse("index.html", {"request": request})


@router.get("/", response_class=HTMLResponse)
async def root(request: Request, token: str = None):
    if not token:
        # Show token input page
        return HTMLResponse("""
        <html><body style="font-family:sans-serif;max-width:400px;margin:100px auto;padding:20px;">
        <h2>🔐 Pet Monitor Dashboard</h2>
        <p>Enter admin token to access dashboard:</p>
        <form>
            <input type="password" name="token" placeholder="Admin token" style="width:100%;padding:10px;margin:10px 0;font-size:16px;">
            <button type="submit" style="width:100%;padding:10px;background:#1a1a2e;color:white;border:none;border-radius:4px;font-size:16px;">Enter</button>
        </form>
        </body></html>
        """)
    return await dashboard(request, token)


@router.get("/api/alarms")
async def api_alarms(
    limit: int = 50,
    offset: int = 0,
    device_id: str = None,
    status: str = None,
    _: bool = Depends(require_admin_token)
):
    alarms = db.list_alarms(limit=limit, offset=offset)
    if device_id:
        alarms = [a for a in alarms if a.device_id == device_id]
    if status:
        alarms = [a for a in alarms if a.status == status]

    return [{
        "id": a.id,
        "device_id": a.device_id,
        "event": a.event,
        "sound_level": a.sound_level,
        "threshold": a.threshold,
        "timestamp": a.timestamp,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "status": a.status,
        "photo_count": a.photo_count
    } for a in alarms]


@router.get("/api/alarms/{alarm_id}")
async def api_alarm_detail(
    alarm_id: int,
    _: bool = Depends(require_admin_token)
):
    alarm = db.get_alarm(alarm_id)
    if not alarm:
        return {"error": "Not found"}

    photos = db.get_photos(alarm_id)
    return {
        "id": alarm.id,
        "device_id": alarm.device_id,
        "event": alarm.event,
        "sound_level": alarm.sound_level,
        "threshold": alarm.threshold,
        "timestamp": alarm.timestamp,
        "created_at": alarm.created_at.isoformat() if alarm.created_at else None,
        "status": alarm.status,
        "photo_count": alarm.photo_count,
        "photos": [{
            "id": p.id,
            "filename": p.filename,
            "path": p.path,
            "timestamp": p.timestamp,
            "size": p.size
        } for p in photos]
    }


@router.get("/api/devices")
async def api_devices(_: bool = Depends(require_admin_token)):
    from app.database import Device
    with db.session() as s:
        devices = s.query(Device).all()
    return [{
        "id": d.id,
        "device_id": d.device_id,
        "name": d.name,
        "last_seen": d.last_seen.isoformat() if d.last_seen else None,
        "is_active": d.is_active
    } for d in devices]


@router.get("/api/health")
async def health():
    return {"status": "healthy", "timestamp": int(__import__('time').time())}


@router.get("/api/v1/health")
async def api_health():
    return {"status": "healthy", "timestamp": int(__import__('time').time())}