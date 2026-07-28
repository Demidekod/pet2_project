# PET2_PROJECT - Pet Monitor (Simplified Architecture)

## Overview
Android tablet sound monitoring → VPS → WebSocket command → Android takes photos → Upload to VPS → Web Dashboard

```
┌─────────────┐     HTTPS/WS      ┌──────────┐     WebSocket      ┌─────────────┐
│  Android    │ ────────────────► │   VPS    │ ─────────────────► │  Android    │
│  Tablet     │   Alarm Event     │  Backend │   TAKE_PHOTOS      │  Camera     │
│  (Mic)      │                   │ (FastAPI)│                    │  (Photos)   │
└─────────────┘                   └──────────┘                    └─────────────┘
                                          │                              │
                                          ▼                              ▼
                                   ┌──────────────┐             ┌──────────────────┐
                                   │   SQLite     │             │  Upload Photos   │
                                   │   Database   │ ◄─────────── │  (HTTP POST)     │
                                   └──────────────┘             └──────────────────┘
                                          │
                                          ▼
                                   ┌──────────────┐
                                   │  Web Dashboard│
                                   └──────────────┘
```

## Architecture Decisions

### Why No Motion UI?
- **Separation of concerns**: Pet Monitor is independent
- **No dependency** on existing container
- **Simpler deployment**: No RTSP/go2rtc complexity
- **Android camera API** is more reliable for foreground service

### Communication Protocol
| Channel | Protocol | Direction | Purpose |
|---------|----------|-----------|---------|
| Alarm | HTTPS POST | Android → VPS | Sound detection event |
| Commands | WebSocket | VPS → Android | TAKE_PHOTOS command |
| Photo Upload | HTTPS POST | Android → VPS | Multipart upload |
| Dashboard | HTTPS | Browser → VPS | Web UI |

### Why WebSocket?
- **Persistent connection** for instant commands
- **Auto-reconnect** with exponential backoff
- **Works through NAT/CGNAT** (outbound from Android)
- **Lightweight** vs polling

---

## Project Structure
```
PET2_PROJECT/
├── android/
│   ├── main.py                    # Kivy UI app
│   ├── buildozer.spec             # Build config
│   ├── config.py                  # Configuration
│   ├── audio/
│   │   ├── recorder.py            # AudioRecord wrapper
│   │   └── analyzer.py            # RMS/dB + alarm detection
│   ├── camera/
│   │   └── camera_service.py      # CameraX photo capture
│   ├── network/
│   │   ├── api_client.py          # HTTPS client
│   │   └── ws_client.py           # WebSocket client
│   └── service/
│       └── monitor_service.py     # Foreground service
├── server/
│   ├── app/
│   │   ├── main.py                # FastAPI app
│   │   ├── models.py              # Pydantic models
│   │   ├── database.py            # SQLite + SQLAlchemy
│   │   ├── auth.py                # Token auth
│   │   ├── alarms.py              # Alarm endpoints
│   │   ├── photos.py              # Photo endpoints
│   │   ├── websocket.py           # WebSocket manager
│   │   └── dashboard.py           # Web UI
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── .env.example
└── docs/
    └── ARCHITECTURE.md
```

---

## Quick Start

### 1. VPS Deployment
```bash
cd PET2_PROJECT/server
cp .env.example .env
# Edit .env with your values
docker-compose up -d --build
```

### 2. Android Build (WSL2/Linux)
```bash
cd PET2_PROJECT/android
pip install buildozer cython
buildozer -v android debug
```

### 3. Install & Configure
1. Install APK on tablet
2. Grant: Microphone, Camera, Battery optimization OFF, Auto-start ON
3. Open app → Settings → Enter VPS URL + Device Token
4. Tap "START MONITORING"

---

## API Endpoints

### VPS (Server)
| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | /health | - | Health check |
| POST | /api/alarm | Device Token | Receive alarm |
| GET | /api/alarms | Bearer Token | List alarms |
| GET | /api/alarms/{id} | Bearer Token | Alarm details |
| POST | /api/photos/upload | Device Token | Upload photo |
| GET | /api/photos/{alarm_id} | Bearer Token | Get photos |
| WS | /ws/device/{device_id} | Device Token | Command channel |
| GET | /dashboard | Bearer Token | Web UI |

### WebSocket Messages (VPS → Android)
```json
{"type": "TAKE_PHOTOS", "alarm_id": 123, "count": 3, "delay_ms": 1000, "quality": 80}
{"type": "PING"}
{"type": "CONFIG_UPDATE", "threshold_db": -35, "cooldown": 30}
```

### WebSocket Messages (Android → VPS)
```json
{"type": "PHOTO_READY", "alarm_id": 123, "photo_index": 1, "size": 45678}
{"type": "PHOTO_UPLOAD_DONE", "alarm_id": 123, "count": 3}
{"type": "STATUS", "sound_level_db": -42.5, "monitoring": true}
{"type": "PONG"}
```

---

## Android Permissions Required
```xml
<uses-permission android:name="android.permission.RECORD_AUDIO" />
<uses-permission android:name="android.permission.CAMERA" />
<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_MICROPHONE" />
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_CAMERA" />
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.WAKE_LOCK" />
<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
<uses-permission android:name="android.permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS" />
```

---

## Configuration

### Android (config.json)
```json
{
  "vps_url": "https://your-vps.com",
  "device_id": "pet-tablet-001",
  "device_token": "your-device-token",
  "sound_threshold_db": -35.0,
  "min_duration_ms": 1000,
  "cooldown_seconds": 30,
  "photo_count": 3,
  "photo_delay_ms": 1000,
  "photo_quality": 80,
  "verify_ssl": false
}
```

### Server (.env)
```env
SECRET_KEY=your-32-char-secret
DATABASE_URL=sqlite:///./data/pet_monitor.db
PHOTO_DIR=/app/photos
ALLOWED_ORIGINS=*
```

---

## Testing Checklist

| Test | Description |
|------|-------------|
| 1 | WiFi: microphone → alarm → VPS |
| 2 | 4G/5G: alarm reaches VPS |
| 3 | Game open: monitoring continues |
| 4 | App swiped away: service runs |
| 5 | Reboot: auto-start works |
| 6 | Loud sound: 3 photos taken & uploaded |
| 7 | Dashboard shows alarm + photos |

---

## License
Internal use only.