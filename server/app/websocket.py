import json
import time
import asyncio
from typing import Dict, Optional, Callable
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends
from fastapi.websockets import WebSocketState

from app.database import get_db, get_device, update_device_seen
from app.auth import verify_device_token

router = APIRouter(prefix="/api/v1", tags=["websocket"])


class ConnectionManager:
    def __init__(self):
        self.connections: Dict[str, WebSocket] = {}
        self.device_info: Dict[str, dict] = {}
        self.message_handlers: Dict[str, Callable] = {}

    async def connect(self, websocket: WebSocket, device_id: str, token: str):
        if not verify_device_token(device_id, token):
            await websocket.close(code=4001, reason="Invalid token")
            return False

        await websocket.accept()
        self.connections[device_id] = websocket
        self.device_info[device_id] = {
            'connected_at': time.time(),
            'last_ping': time.time(),
            'status': 'connected'
        }
        update_device_seen(next(get_db()), device_id)
        return True

    def disconnect(self, device_id: str):
        self.connections.pop(device_id, None)
        self.device_info.pop(device_id, None)

    async def send(self, device_id: str, message: dict) -> bool:
        ws = self.connections.get(device_id)
        if ws and ws.client_state == WebSocketState.CONNECTED:
            try:
                await ws.send_text(json.dumps(message))
                return True
            except Exception:
                self.disconnect(device_id)
        return False

    async def broadcast(self, message: dict):
        for device_id in list(self.connections.keys()):
            await self.send(device_id, message)

    def set_handler(self, msg_type: str, handler: Callable):
        self.message_handlers[msg_type] = handler


manager = ConnectionManager()


@router.websocket("/ws/{device_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    device_id: str,
    token: str = Query(...),
    db = Depends(get_db)
):
    if not await manager.connect(websocket, device_id, token):
        return

    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                await handle_message(device_id, msg)
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        manager.disconnect(device_id)
    except Exception:
        manager.disconnect(device_id)


async def handle_message(device_id: str, msg: dict):
    msg_type = msg.get('type')

    # Update device info
    if device_id in manager.device_info:
        manager.device_info[device_id]['last_ping'] = time.time()

    handler = manager.message_handlers.get(msg_type)
    if handler:
        await handler(device_id, msg)

    # Built-in handlers
    if msg_type == 'PING':
        await manager.send(device_id, {'type': 'PONG'})
    elif msg_type == 'STATUS':
        if device_id in manager.device_info:
            manager.device_info[device_id]['status'] = 'monitoring' if msg.get('monitoring') else 'idle'
            manager.device_info[device_id]['sound_level_db'] = msg.get('sound_level_db')


async def send_take_photos(
    device_id: str,
    alarm_id: int,
    photo_count: int = 3,
    photo_delay_ms: int = 1000,
    quality: int = 80
) -> bool:
    """Send TAKE_PHOTOS command to device"""
    message = {
        'type': 'TAKE_PHOTOS',
        'alarm_id': alarm_id,
        'photo_count': photo_count,
        'photo_delay_ms': photo_delay_ms,
        'quality': quality
    }
    return await manager.send(device_id, message)


async def send_config_update(device_id: str, **kwargs) -> bool:
    """Send config update to device"""
    message = {'type': 'CONFIG_UPDATE', **kwargs}
    return await manager.send(device_id, message)


def get_device_status(device_id: str) -> Optional[dict]:
    return manager.device_info.get(device_id)