import json
import time
import threading
import requests
from kivy.logger import Logger
from kivy.utils import platform


class APIClient:
    def __init__(self, config):
        self.config = config
        self._session = None
        self._lock = threading.Lock()

    def _get_session(self):
        if self._session is None:
            self._session = requests.Session()
            self._session.verify = self.config.get('verify_ssl', False)
            self._session.headers.update({
                'User-Agent': f'PetMonitor/{self.config.get("app_version", "1.0.0")}',
                'Authorization': f'Bearer {self.config.get("device_token", "")}',
                'Content-Type': 'application/json',
            })
        return self._session

    def send_alarm(self, sound_level_db: float, threshold_db: float) -> dict:
        url = f"{self.config.get('vps_url', '')}/api/v1/alarms"
        device_id = self.config.get('device_id', 'unknown')

        payload = {
            'device_id': device_id,
            'event': 'sound_alarm',
            'sound_level': round(sound_level_db, 1),
            'threshold': round(threshold_db, 1),
            'timestamp': int(time.time()),
            'app_version': self.config.get('app_version', '1.0.0'),
        }

        try:
            session = self._get_session()
            response = session.post(url, json=payload, timeout=15)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            Logger.error(f'APIClient: Alarm send error: {e}')
            return {'error': str(e), 'success': False}

    def upload_photos(self, alarm_id: int, photos: list) -> dict:
        url = f"{self.config.get('vps_url', '')}/api/v1/photos/upload"
        device_id = self.config.get('device_id', 'unknown')

        try:
            session = self._get_session()
            files = []
            for photo in photos:
                if 'path' in photo and os.path.exists(photo['path']):
                    with open(photo['path'], 'rb') as f:
                        files.append(('photos', (os.path.basename(photo['path']), f, 'image/jpeg')))

            data = {
                'device_id': device_id,
                'alarm_id': str(alarm_id),
            }

            response = session.post(url, data=data, files=files, timeout=30)
            response.raise_for_status()
            return response.json()

        except Exception as e:
            Logger.error(f'APIClient: Photo upload error: {e}')
            return {'error': str(e), 'success': False}

    def test_connection(self) -> tuple:
        url = f"{self.config.get('vps_url', '')}/api/v1/health"
        try:
            session = self._get_session()
            response = session.get(url, timeout=10)
            if response.status_code == 200:
                return True, response.json()
            return False, f'HTTP {response.status_code}'
        except Exception as e:
            return False, str(e)

    def close(self):
        if self._session:
            self._session.close()
            self._session = None


import os