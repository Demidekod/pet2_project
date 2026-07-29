import numpy as np
import time
from kivy.logger import Logger


class AudioAnalyzer:
    def __init__(self, sample_rate=16000, smoothing_factor=0.3):
        self.sample_rate = sample_rate
        self.smoothing_factor = smoothing_factor
        self._smoothed_db = -120.0
        self._calibration_offset = 0.0
        self._reference = 32768.0

    def calculate_db(self, audio_data: bytes) -> float:
        if not audio_data or len(audio_data) < 2:
            return -120.0

        samples = np.frombuffer(audio_data, dtype=np.int16)
        if len(samples) == 0:
            return -120.0

        rms = np.sqrt(np.mean(samples.astype(np.float32) ** 2))

        if rms <= 0:
            db = -120.0
        else:
            db = 20 * np.log10(rms / self._reference) + self._calibration_offset

        self._smoothed_db = (self.smoothing_factor * db +
                            (1 - self.smoothing_factor) * self._smoothed_db)
        return self._smoothed_db

    def set_calibration(self, offset_db: float):
        self._calibration_offset = offset_db
        Logger.info(f'AudioAnalyzer: Calibration offset set to {offset_db} dB')

    def set_smoothing(self, factor: float):
        self.smoothing_factor = max(0.0, min(1.0, factor))

    @property
    def current_db(self):
        return self._smoothed_db


class AlarmDetector:
    def __init__(self, threshold_db=-40.0, cooldown_seconds=30,
                 min_duration_ms=1000, hysteresis_db=3.0):
        self.threshold_db = threshold_db
        self.cooldown_seconds = cooldown_seconds
        self.min_duration_ms = min_duration_ms
        self.hysteresis_db = hysteresis_db
        self._release_threshold = threshold_db - hysteresis_db

        self._last_alarm_time = 0
        self._alarm_active = False
        self._above_threshold_start = 0
        self._alarm_count = 0

    def check(self, current_db: float) -> tuple[bool, dict]:
        now = time.time()
        info = {
            'current_db': current_db,
            'threshold_db': self.threshold_db,
            'cooldown_remaining': 0,
            'above_threshold_ms': 0,
        }

        if self._alarm_active:
            if current_db < self._release_threshold:
                self._alarm_active = False
                Logger.info(f'AlarmDetector: Released at {current_db:.1f} dB')
            info['cooldown_remaining'] = self.cooldown_seconds - (now - self._last_alarm_time)
            return False, info

        if now - self._last_alarm_time < self.cooldown_seconds:
            info['cooldown_remaining'] = self.cooldown_seconds - (now - self._last_alarm_time)
            return False, info

        if current_db > self.threshold_db:
            if self._above_threshold_start == 0:
                self._above_threshold_start = now * 1000

            duration = (now * 1000) - self._above_threshold_start
            info['above_threshold_ms'] = duration

            if duration >= self.min_duration_ms:
                self._alarm_active = True
                self._last_alarm_time = now
                self._above_threshold_start = 0
                self._alarm_count += 1
                info['triggered'] = True
                Logger.info(f'AlarmDetector: ALARM #{self._alarm_count} at {current_db:.1f} dB')
                return True, info
        else:
            self._above_threshold_start = 0

        return False, info

    def reset_cooldown(self):
        self._last_alarm_time = 0

    def set_threshold(self, threshold_db: float):
        self.threshold_db = threshold_db
        self._release_threshold = threshold_db - self.hysteresis_db

    def set_cooldown(self, seconds: float):
        self.cooldown_seconds = seconds

    def set_min_duration(self, ms: int):
        self.min_duration_ms = ms

    def set_hysteresis(self, db: float):
        self.hysteresis_db = db
        self._release_threshold = self.threshold_db - self.hysteresis_db

    @property
    def alarm_count(self):
        return self._alarm_count

    @property
    def is_in_cooldown(self):
        return time.time() - self._last_alarm_time < self.cooldown_seconds

    @property
    def time_since_last_alarm(self):
        return time.time() - self._last_alarm_time

    def get_status(self):
        return {
            'threshold_db': self.threshold_db,
            'cooldown_seconds': self.cooldown_seconds,
            'min_duration_ms': self.min_duration_ms,
            'hysteresis_db': self.hysteresis_db,
            'alarm_count': self._alarm_count,
            'in_cooldown': self.is_in_cooldown,
            'last_alarm_ago': self.time_since_last_alarm if self._last_alarm_time else None,
        }