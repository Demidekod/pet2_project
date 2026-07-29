import json
import time
import threading
import websocket
from kivy.logger import Logger
from kivy.clock import Clock


class WSClient:
    def __init__(self, config, on_message=None, on_open=None, on_close=None, on_error=None):
        self.config = config
        self._ws = None
        self._thread = None
        self._running = False
        self._reconnect_delay = config.get('ws_reconnect_base', 5)
        self._max_reconnect_delay = config.get('ws_reconnect_max', 300)
        self._connected = False
        self._lock = threading.Lock()

        self.on_message = on_message
        self.on_open = on_open
        self.on_close = on_close
        self.on_error = on_error

    def connect(self):
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        while self._running:
            try:
                self._connect_once()
            except Exception as e:
                Logger.error(f'WSClient: Connection error: {e}')

            if not self._running:
                break

            Logger.info(f'WSClient: Reconnecting in {self._reconnect_delay}s...')
            time.sleep(self._reconnect_delay)
            self._reconnect_delay = min(self._reconnect_delay * 2, self._max_reconnect_delay)

    def _connect_once(self):
        url = self.config.get('vps_url', '').replace('https://', 'wss://').replace('http://', 'ws://')
        device_id = self.config.get('device_id', 'unknown')
        token = self.config.get('device_token', '')
        ws_url = f"{url}/api/v1/ws/{device_id}?token={token}"

        self._ws = websocket.WebSocketApp(
            ws_url,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
        )

        self._ws.run_forever(ping_interval=20, ping_timeout=10)

    def _on_open(self, ws):
        Logger.info('WSClient: Connected')
        self._connected = True
        self._reconnect_delay = self.config.get('ws_reconnect_base', 5)
        if self.on_open:
            Clock.schedule_once(lambda dt: self.on_open())

    def _on_message(self, ws, message):
        try:
            data = json.loads(message)
            if self.on_message:
                Clock.schedule_once(lambda dt: self.on_message(data))
        except json.JSONDecodeError:
            Logger.warning(f'WSClient: Invalid JSON: {message}')

    def _on_error(self, ws, error):
        Logger.error(f'WSClient: Error: {error}')
        if self.on_error:
            Clock.schedule_once(lambda dt: self.on_error(str(error)))

    def _on_close(self, ws, close_status_code, close_msg):
        Logger.info(f'WSClient: Disconnected: {close_status_code} - {close_msg}')
        self._connected = False
        if self.on_close:
            Clock.schedule_once(lambda dt: self.on_close(close_status_code, close_msg))

    def send(self, data: dict):
        if self._ws and self._connected:
            try:
                self._ws.send(json.dumps(data))
            except Exception as e:
                Logger.error(f'WSClient: Send error: {e}')

    def send_ping(self):
        self.send({'type': 'PING'})

    def send_status(self, sound_level_db: float, monitoring: bool):
        self.send({
            'type': 'STATUS',
            'sound_level_db': round(sound_level_db, 1),
            'monitoring': monitoring,
            'timestamp': int(time.time()),
        })

    def send_photo_ready(self, alarm_id: int, photo_index: int, size: int):
        self.send({
            'type': 'PHOTO_READY',
            'alarm_id': alarm_id,
            'photo_index': photo_index,
            'size': size,
            'timestamp': int(time.time()),
        })

    def send_photos_done(self, alarm_id: int, count: int):
        self.send({
            'type': 'PHOTO_UPLOAD_DONE',
            'alarm_id': alarm_id,
            'count': count,
            'timestamp': int(time.time()),
        })

    def close(self):
        self._running = False
        if self._ws:
            self._ws.close()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    @property
    def connected(self):
        return self._connected