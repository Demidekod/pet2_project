import os
import time
import threading
from pathlib import Path
from kivy.logger import Logger
from kivy.utils import platform

try:
    from jnius import autoclass
    ANDROID = True
except ImportError:
    ANDROID = False


class CameraManager:
    def __init__(self, config):
        self.config = config
        self._camera = None
        self._camera_id = config.get('camera_id', 0)
        self._photo_count = config.get('photo_count', 3)
        self._photo_delay_ms = config.get('photo_delay_ms', 1000)
        self._quality = config.get('photo_quality', 80)
        self._output_dir = Path(config.get('photo_output_dir', 'photos'))

    def initialize(self):
        if ANDROID:
            return self._init_android()
        else:
            return self._init_desktop()

    def _init_android(self):
        try:
            self.Camera = autoclass('android.hardware.Camera')
            self.CameraParameters = autoclass('android.hardware.Camera$Parameters')
            self.PythonActivity = autoclass('org.kivy.android.PythonActivity')
            self.activity = self.PythonActivity.mActivity

            self._camera = self.Camera.open(self._camera_id)
            if not self._camera:
                Logger.error('CameraManager: Failed to open camera')
                return False

            params = self._camera.getParameters()
            params.setFocusMode(self.CameraParameters.FOCUS_MODE_CONTINUOUS_PICTURE)
            params.setPictureFormat(self.CameraParameters.PICTURE_FORMAT_JPEG)
            params.setJpegQuality(self._quality)
            self._camera.setParameters(params)

            Logger.info(f'CameraManager: Camera {self._camera_id} initialized')
            return True
        except Exception as e:
            Logger.error(f'CameraManager: Init error: {e}')
            return False

    def _init_desktop(self):
        try:
            import cv2
            self._cv2 = cv2
            self._cap = cv2.VideoCapture(self._camera_id)
            if not self._cap.isOpened():
                Logger.error('CameraManager: Cannot open desktop camera')
                return False
            Logger.info(f'CameraManager: Desktop camera {self._camera_id} initialized')
            return True
        except ImportError:
            Logger.warning('CameraManager: OpenCV not available')
            return False

    def take_photo(self, output_path: str) -> bool:
        if ANDROID:
            return self._take_photo_android(output_path)
        else:
            return self._take_photo_desktop(output_path)

    def _take_photo_android(self, output_path: str) -> bool:
        if not self._camera:
            Logger.error('CameraManager: Camera not initialized')
            return False

        try:
            result = [None]
            error = [None]

            class PictureCallback(autoclass('android.hardware.Camera$PictureCallback')):
                def onPictureTaken(self, data, camera):
                    try:
                        with open(output_path, 'wb') as f:
                            f.write(data)
                        result[0] = True
                    except Exception as e:
                        error[0] = str(e)
                        result[0] = False

            callback = PictureCallback()
            self._camera.takePicture(None, None, callback)

            timeout = time.time() + 5
            while time.time() < timeout:
                if result[0] is not None:
                    break
                time.sleep(0.1)

            if error[0]:
                Logger.error(f'CameraManager: Photo error: {error[0]}')
                return False

            if result[0] and os.path.exists(output_path):
                Logger.info(f'CameraManager: Photo saved to {output_path}')
                return True

            Logger.error('CameraManager: Photo timeout')
            return False

        except Exception as e:
            Logger.error(f'CameraManager: Take photo error: {e}')
            return False

    def _take_photo_desktop(self, output_path: str) -> bool:
        try:
            ret, frame = self._cap.read()
            if not ret:
                Logger.error('CameraManager: Failed to capture frame')
                return False

            self._output_dir.mkdir(parents=True, exist_ok=True)
            self._cv2.imwrite(output_path, frame,
                            [self._cv2.IMWRITE_JPEG_QUALITY, self._quality])
            Logger.info(f'CameraManager: Desktop photo saved to {output_path}')
            return True
        except Exception as e:
            Logger.error(f'CameraManager: Desktop photo error: {e}')
            return False

    def take_photos_sequence(self, count=None, delay_ms=None, alarm_id=None):
        count = count or self._photo_count
        delay_ms = delay_ms or self._photo_delay_ms
        photos = []

        self._output_dir.mkdir(parents=True, exist_ok=True)

        for i in range(count):
            timestamp = int(time.time() * 1000)
            suffix = f"_a{alarm_id}_p{i+1}_{timestamp}.jpg" if alarm_id else f"_p{i+1}_{timestamp}.jpg"
            output_path = self._output_dir / f"photo{suffix}"

            success = self.take_photo(str(output_path))
            if success:
                photos.append({
                    'path': str(output_path),
                    'index': i + 1,
                    'timestamp': timestamp,
                    'size': os.path.getsize(output_path) if os.path.exists(output_path) else 0
                })

            if i < count - 1:
                time.sleep(delay_ms / 1000.0)

        return photos

    def release(self):
        if ANDROID and self._camera:
            try:
                self._camera.release()
            except Exception:
                pass
            self._camera = None
        elif hasattr(self, '_cap') and self._cap:
            try:
                self._cap.release()
            except Exception:
                pass

    def __del__(self):
        self.release()