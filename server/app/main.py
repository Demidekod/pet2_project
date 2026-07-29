from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
import os
from pathlib import Path

from app.alarms import router as alarms_router
from app.photos import router as photos_router
from app.dashboard import router as dashboard_router
from app.websocket import router as ws_router

# Ensure photo directory exists
photo_dir = Path(os.getenv('PHOTO_DIR', '/app/photos'))
photo_dir.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="Pet Monitor API",
    description="Backend for Android Pet Monitor",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for photos
app.mount("/photos", StaticFiles(directory=photo_dir), name="photos")

# Include routers
app.include_router(alarms_router)
app.include_router(photos_router)
app.include_router(dashboard_router)
app.include_router(ws_router)


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return JSONResponse({"error": "Not found"}, status_code=404)


@app.exception_handler(500)
async def server_error_handler(request: Request, exc):
    return JSONResponse({"error": "Internal server error"}, status_code=500)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)