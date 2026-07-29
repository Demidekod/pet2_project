import json
import os
from pathlib import Path
from kivy.logger import Logger
from kivy.utils import platform


class Config:
    DEFAULT_CONFIG = {
        'vps_url': 'https://your-vps.com',
        'device_id': 'pet-tablet-001',
        'device_token': '',
        'sound_threshold_db': -35.0,
        'min_duration_ms': 1000,
        'cooldown_seconds': 30,
        'photo_count': 3,
        'photo_delay_ms': 1000,
        'photo_quality': 80,
        'verify_ssl': False,
        'ws_reconnect_base': 5,
        'ws_reconnect_max': 300,
    }

    def __init__(self):
        self._config = self.DEFAULT_CONFIG.copy()
        self._config_dir = self._get_config_dir()
        self._config_file = self._config_dir / 'config.json'
        self.load()

    def _get_config_dir(self):
        if platform == 'android':
            from android import activity
            context = activity.getApplicationContext()
            files_dir = context.getFilesDir()
            return Path(files_dir.getAbsolutePath())
        else:
            config_home = os.environ.get('XDG_CONFIG_HOME',
                                         os.path.expanduser('~/.config'))
            return Path(config_home) / 'pet2_monitor'

    def load(self):
        try:
            if self._config_file.exists():
                with open(self._config_file, 'r') as f:
                    loaded = json.load(f)
                    self._config.update(loaded)
                Logger.info(f'Config: Loaded from {self._config_file}')
            else:
                Logger.info('Config: Using defaults')
        except Exception as e:
            Logger.error(f'Config: Load failed: {e}')

    def save(self):
        try:
            self._config_dir.mkdir(parents=True, exist_ok=True)
            with open(self._config_file, 'w') as f:
                json.dump(self._config, f, indent=2)
            Logger.info(f'Config: Saved to {self._config_file}')
        except Exception as e:
            Logger.error(f'Config: Save failed: {e}')

    def get(self, key, default=None):
        return self._config.get(key, default)

    def set(self, key, value):
        self._config[key] = value

    def update(self, data: dict):
        self._config.update(data)

    def as_dict(self):
        return self._config.copy()


config = Config()