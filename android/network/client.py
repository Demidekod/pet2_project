import json
import time
import threading
import asyncio
import websockets
import requests
from kivy.logger import Logger
from kivy.clock import Clock


class VPSClient:
    def __init__(self, config):
        self.config = config
        self._session = None
        self._ws = None
        self._ws_task = None
        self._ws_connected = False
        self._reconnect_delay = config.get('ws_reconnect_base', 5)
        self._max_reconnect_delay = config.get('ws_reconnect_max', 300)
        self._message_handlers = {}
        self._lock = threading.Lock()

    def _get_session(self):
        if self._session is None:
            self._session = requests.Session()
            self._session.verify = self.config.get('verify_ssl', False)
            self._session.headers.update({
                'User-Agent': 'PetMonitor/1.0',
                'Authorization': f'Bearer {self.config.get("device_token", "")}',
            })
        return self._session

    def send_alarm(self, sound_level: float, threshold: float) -> dict:
        url = f"{self.config.get('vps_url').rstrip('/')}/api/v1/alarms"
        payload = {
            'device_id': self.config.get('device_id'),
            'event': 'sound_alarm',
            'sound_level': round(sound_level, 1),
            'threshold': round(threshold, 1),
            'timestamp': int(time.time()),
            'app_version': '1.0.0',
        }

        try:
            session = self._get_session()
            response = session.post(
                url,
                json=payload,
                timeout=15,
            )
            if response.status_code == 200:
                return response.json()
            else:
                Logger.error(f'VPSClient: Alarm failed: {response.status_code} - {response.text}')
                return {'error': f'HTTP {response.status_code}'}
        except Exception as e:
            Logger.error(f'VPSClient: Alarm exception: {e}')
            return {'error': str(e)}

    def upload_photos(self, alarm_id: str, photo_paths: list) -> bool:
        url = f"{self.config.get('vps_url').rstrip('/')}/api/v1/photos"
        files = []
        for i, path in enumerate(photo_paths):
            try:
                files.append(('photos', (f'photo_{i+1}.jpg', open(path, 'rb'), 'image/jpeg')))
            except Exception as e:
                Logger.error(f'VPSClient: Failed to open {path}: {e}')

        if not files:
            return False

        data = {'alarm_id': alarm_id, 'device_id': self.config.get('device_id')}

        try:
            session = self._get_session()
            response = session.post(url, data=data, files=files, timeout=30)
            for _, (_, f, _) in files:
                f.close()

            if response.status_code == 200:
                Logger.info(f'VPSClient: Uploaded {len(photos)} photos for alarm {alarm_id}')
                return True
            else:
                Logger.error(f'VPSClient: Upload failed: {response.status_code}')
                return False
        except Exception as e:
            Logger.error(f'VPSClient: Upload exception: {e}')
            return False

    def test_connection(self) -> tuple[bool, str]:
        url = f"{self.config.get('vps_url').rstrip('/')}/api/v1/health"
        try:
            session = self._get_session()
            response = session.get(url, timeout=10)
            if response.status_code == 200:
                return True, 'Connected'
            else:
                return False, f'HTTP {response.status_code}'
        except Exception as e:
            return False, str(e)

    # WebSocket for command channel
    def start_ws(self, on_message=None, on_command=None):
        self._message_handlers['command'] = on_command
        self._ws_task = threading.Thread(target=self._ws_loop, daemon=True)
        self._ws_task.start()

    def stop_ws(self):
        if self._ws:
            asyncio.run_coroutine_threadsafe(self._ws.close(), asyncio.get_event_loop())

    def _ws_loop(self):
        asyncio.run(self._ws_connect())

    async def _ws_connect(self):
        url = self.config.get('vps_url').replace('https://', 'wss://').replace('http://', 'ws://')
        url = f"{url.rstrip('/')}/api/v1/ws/{self.config.get('device_id')}"

        while True:
            try:
                Logger.info(f'VPSClient: Connecting to WebSocket: {url}')
                async with websockets.connect(
                    url,
                    extra_headers={'Authorization': f'Bearer {self.config.get("device_token", "")}'},
                    ping_interval=20,
                    ping_timeout=10,
                ) as ws:
                    self._ws = ws
                    self._ws_connected = True
                    self._reconnect_delay = self.config.get('ws_reconnect_base', 5)
                    Logger.info('VPSClient: WebSocket connected')

                    async for message in ws:
                        await self._handle_ws_message(message)

            except Exception as e:
                self._ws_connected = False
                Logger.warning(f'VPSClient: WebSocket error: {e}, reconnecting in {self._reconnect_delay}s')
                await asyncio.sleep(self._reconnect_delay)
                self._reconnect_delay = min(self._reconnect_delay * 2, self._max_reconnect_delay)

    async def _handle_ws_message(self, message):
        try:
            data = json.loads(message)
            msg_type = data.get('type')
            if msg_type == 'command':
                handler = self._message_handlers.get('command')
                if handler:
                    # Run handler in thread to avoid blocking
                    threading.Thread(target=handler, args=(data,), daemon=True).start()
            elif msg_type == 'ping':
                await self._ws.send(json.dumps({'type': 'pong'}))
        except Exception as e:
            Logger.error(f'VPSClient: WS message error: {e}')

    @property
    def is_ws_connected(self):
        return self._ws_connected