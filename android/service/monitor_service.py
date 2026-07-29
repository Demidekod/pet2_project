import threading
import time
import os
from pathlib import Path
from kivy.logger import Logger
from kivy.clock import Clock

from audio.recorder import AudioRecorder
from audio.analyzer import AudioAnalyzer, AlarmDetector
from camera.manager import CameraManager
from network.api_client import VPSClient
from network.ws_client import WSClient
from config import config


class MonitorService:
    def __init__(self, config):
        self.config = config
        self._running = False
        self._thread = None

        # Components
        self.recorder = None
        self.analyzer = None
        self.detector = None
        self.camera = None
        self.api = None
        self.ws = None

        # State
        self._monitoring = False
        self._current_db = -120.0
        self._alarm_count = 0
        self._last_alarm_time = 0

    def start(self):
        if self._running:
            Logger.warning('MonitorService: Already running')
            return False

        Logger.info('MonitorService: Starting...')

        try:
            # Initialize components
            self.recorder = AudioRecorder(
                sample_rate=self.config.get('sample_rate', 16000),
                chunk_size=self.config.get('chunk_size', 1024)
            )
            self.analyzer = AudioAnalyzer(
                sample_rate=self.config.get('sample_rate', 16000),
                smoothing_factor=self.config.get('smoothing_factor', 0.3)
            )
            self.detector = AlarmDetector(
                threshold_db=self.config.get('sound_threshold_db', -35.0),
                cooldown_seconds=self.config.get('cooldown_seconds', 30),
                min_duration_ms=self.config.get('min_duration_ms', 1000),
                hysteresis_db=self.config.get('hysteresis_db', 3.0)
            )

            # Camera
            self.camera = CameraManager(self.config)
            if not self.camera.initialize(self.config.get('camera_id', 0)):
                Logger.error('MonitorService: Camera init failed')
                return False

            # Network
            self.api = VPSClient(self.config)

            # WebSocket
            self.ws = WSClient(
                self.config,
                on_message=self._handle_ws_message,
                on_open=self._on_ws_open,
                on_close=self._on_ws_close,
                on_error=self._on_ws_error
            )

            # Start audio
            self.recorder.start()
            self._monitoring = True
            self._running = True

            # Start WebSocket
            self.ws.connect()

            # Start monitoring loop
            self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self._thread.start()

            Logger.info('MonitorService: Started successfully')
            return True

        except Exception as e:
            Logger.error(f'MonitorService: Start failed: {e}')
            self.stop()
            return False

    def stop(self):
        if not self._running:
            return

        Logger.info('MonitorService: Stopping...')
        self._running = False
        self._monitoring = False

        if self.ws:
            self.ws.close()

        if self.recorder:
            self.recorder.stop()

        if self.camera:
            self.camera.release()

        if self.api:
            self.api.close()

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

        Logger.info('MonitorService: Stopped')

    def _monitor_loop(self):
        while self._running:
            try:
                if not self._monitoring:
                    time.sleep(0.5)
                    continue

                # Read audio
                audio_data = self.recorder.read()
                if not audio_data:
                    time.sleep(0.05)
                    continue

                # Analyze
                db = self.analyzer.calculate_db(audio_data)
                self._current_db = db

                # Send periodic status
                if int(time.time()) % 10 == 0:
                    self.ws.send_status(db, self._monitoring)

                # Check alarm
                alarm, info = self.detector.check(db)
                if alarm:
                    self._trigger_alarm(db, info)

                time.sleep(0.1)

            except Exception as e:
                Logger.error(f'MonitorService: Loop error: {e}')
                time.sleep(1.0)

    def _trigger_alarm(self, db, info):
        self._alarm_count += 1
        self._last_alarm_time = time.time()

        Logger.info(f'MonitorService: ALARM #{self._alarm_count} at {db:.1f} dB')

        # Send alarm to VPS
        response = self.api.send_alarm(db, self.config.get('sound_threshold_db', -35.0))

        if 'error' in response:
            Logger.error(f'MonitorService: Alarm send failed: {response["error"]}')
            return

        alarm_id = response.get('alarm_id')
        if not alarm_id:
            Logger.error('MonitorService: No alarm_id in response')
            return

        Logger.info(f'MonitorService: Alarm created with ID {alarm_id}')

        # Take photos (will be triggered by VPS command via WebSocket)
        # But we can also proactively take photos if VPS doesn't send command
        # For now, wait for TAKE_PHOTOS command

    def _handle_ws_message(self, data):
        msg_type = data.get('type')
        if msg_type == 'TAKE_PHOTOS':
            self._take_photos(data)
        elif msg_type == 'PING':
            self.ws.send({'type': 'PONG'})
        elif msg_type == 'CONFIG_UPDATE':
            self._update_config(data)

    def _take_photos(self, data):
        alarm_id = data.get('alarm_id')
        count = data.get('photo_count', self.config.get('photo_count', 3))
        delay = data.get('photo_delay_ms', self.config.get('photo_delay_ms', 1000))
        quality = data.get('quality', self.config.get('photo_quality', 80))

        Logger.info(f'MonitorService: Taking {count} photos for alarm {alarm_id}')

        photos = self.camera.take_photos_sequence(
            count=count,
            delay_ms=delay,
            quality=quality
        )

        if photos:
            Logger.info(f'MonitorService: Uploading {len(photos)} photos')
            result = self.api.upload_photos(alarm_id, photos)
            if result.get('success'):
                Logger.info('MonitorService: Photos uploaded successfully')
                self.ws.send_photos_done(alarm_id, len(photos))
            else:
                Logger.error(f'MonitorService: Photo upload failed: {result}')
        else:
            Logger.error('MonitorService: No photos captured')

    def _on_ws_open(self):
        Logger.info('MonitorService: WebSocket opened')

    def _on_ws_close(self, code, msg):
        Logger.warning(f'MonitorService: WebSocket closed: {code} - {msg}')

    def _on_ws_error(self, error):
        Logger.error(f'MonitorService: WebSocket error: {error}')

    def _update_config(self, data):
        if 'threshold_db' in data:
            self.detector.set_threshold(data['threshold_db'])
            Logger.info(f'MonitorService: Threshold updated to {data["threshold_db"]} dB')
        if 'cooldown' in data:
            self.detector.set_cooldown(data['cooldown'])
            Logger.info(f'MonitorService: Cooldown updated to {data["cooldown"]}s')

    @property
    def is_monitoring(self):
        return self._monitoring

    @property
    def current_db(self):
        return self._current_db

    @property
    def alarm_count(self):
        return self._alarm_count

    def get_status(self):
        return {
            'monitoring': self._monitoring,
            'current_db': round(self._current_db, 1),
            'threshold_db': self.config.get('sound_threshold_db', -35.0),
            'alarm_count': self._alarm_count,
            'last_alarm_ago': round(time.time() - self._last_alarm_time, 1) if self._last_alarm_time else None,
            'ws_connected': self.ws.connected if self.ws else False,
            'detector_status': self.detector.get_status() if self.detector else {},
        }

    def set_monitoring(self, enabled: bool):
        self._monitoring = enabled
        Logger.info(f'MonitorService: Monitoring {"enabled" if enabled else "disabled"}')

    def test_alarm(self):
        """Trigger a test alarm"""
        db = self.config.get('sound_threshold_db', -35.0) + 5
        self._trigger_alarm(db, {'test': True})

    def test_camera(self):
        """Take a test photo"""
        timestamp = int(time.time() * 1000)
        path = Path(f'/sdcard/PetMonitor/test_{timestamp}.jpg')
        path.parent.mkdir(parents=True, exist_ok=True)

        if self.camera.take_photo(str(path), self.config.get('photo_quality', 80)):
            Logger.info(f'MonitorService: Test photo saved to {path}')
            return str(path)
        return None


import time