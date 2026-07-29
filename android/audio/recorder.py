import threading
import time
from kivy.logger import Logger
from kivy.utils import platform

try:
    from jnius import autoclass
    ANDROID = True
except ImportError:
    ANDROID = False


class AudioRecorder:
    def __init__(self, sample_rate=16000, chunk_size=1024):
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size
        self._recording = False
        self._thread = None
        self._buffer = bytearray()
        self._lock = threading.Lock()

        if ANDROID:
            self._init_android()
        else:
            self._init_desktop()

    def _init_android(self):
        self.AudioRecord = autoclass('android.media.AudioRecord')
        self.MediaRecorder = autoclass('android.media.MediaRecorder')
        self.AudioFormat = autoclass('android.media.AudioFormat')
        self.AudioSource = autoclass('android.media.MediaRecorder$AudioSource')

        self.CHANNEL_CONFIG = self.AudioFormat.CHANNEL_IN_MONO
        self.AUDIO_FORMAT = self.AudioFormat.ENCODING_PCM_16BIT
        self.AUDIO_SOURCE = self.MediaRecorder.AudioSource.MIC

        self.min_buffer_size = self.AudioRecord.getMinBufferSize(
            self.sample_rate,
            self.CHANNEL_CONFIG,
            self.AUDIO_FORMAT
        )
        self.buffer_size = max(self.min_buffer_size, self.chunk_size * 4)

    def _init_desktop(self):
        try:
            import sounddevice as sd
            self._sd = sd
            self._desktop_available = True
        except ImportError:
            try:
                import pyaudio
                self._pyaudio = pyaudio
                self._desktop_available = True
            except ImportError:
                self._desktop_available = False
                Logger.warning('AudioRecorder: No desktop audio backend')

    def start(self):
        if self._recording:
            return

        if ANDROID:
            self._start_android()
        else:
            self._start_desktop()

        self._recording = True
        Logger.info(f'AudioRecorder: Started at {self.sample_rate}Hz')

    def _start_android(self):
        self._recorder = self.AudioRecord(
            self.AUDIO_SOURCE,
            self.sample_rate,
            self.CHANNEL_CONFIG,
            self.AUDIO_FORMAT,
            self.buffer_size
        )

        state = self._recorder.getState()
        if state != self.AudioRecord.STATE_INITIALIZED:
            raise RuntimeError(f'AudioRecord init failed: state={state}')

        self._recorder.startRecording()

        self._thread = threading.Thread(target=self._record_loop_android, daemon=True)
        self._thread.start()

    def _record_loop_android(self):
        buffer = bytearray(self.chunk_size * 2)

        while self._recording:
            try:
                result = self._recorder.read(buffer, 0, len(buffer))
                if result > 0:
                    with self._lock:
                        self._buffer.extend(buffer[:result])
                elif result == self.AudioRecord.ERROR_INVALID_OPERATION:
                    Logger.error('AudioRecorder: Invalid operation')
                    break
                elif result == self.AudioRecord.ERROR_BAD_VALUE:
                    Logger.error('AudioRecorder: Bad value')
                    break
            except Exception as e:
                Logger.error(f'AudioRecorder: Read error: {e}')
                break
            time.sleep(0.01)

    def _start_desktop(self):
        if not self._desktop_available:
            return

        if hasattr(self, '_sd'):
            def callback(indata, frames, time_info, status):
                if self._recording:
                    with self._lock:
                        self._buffer.extend(indata.tobytes())

            self._stream = self._sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype='int16',
                blocksize=self.chunk_size,
                callback=callback
            )
            self._stream.start()

        elif hasattr(self, '_pyaudio'):
            self._pa = self._pyaudio.PyAudio()
            self._stream = self._pa.open(
                format=self._pyaudio.paInt16,
                channels=1,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk_size,
                stream_callback=self._pyaudio_callback
            )
            self._stream.start_stream()

    def _pyaudio_callback(self, in_data, frame_count, time_info, status):
        if self._recording:
            with self._lock:
                self._buffer.extend(in_data)
        return (None, self._pyaudio.paContinue)

    def read(self, size=None):
        with self._lock:
            if size is None:
                size = self.chunk_size * 2

            if len(self._buffer) >= size:
                data = bytes(self._buffer[:size])
                self._buffer = self._buffer[size:]
                return data
            elif len(self._buffer) > 0:
                data = bytes(self._buffer)
                self._buffer.clear()
                return data
        return None

    def stop(self):
        if not self._recording:
            return

        self._recording = False

        if ANDROID and self._recorder:
            try:
                self._recorder.stop()
                self._recorder.release()
            except Exception as e:
                Logger.error(f'AudioRecorder: Stop error: {e}')
            self._recorder = None

        elif hasattr(self, '_stream') and self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception as e:
                Logger.error(f'AudioRecorder: Stream stop error: {e}')

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

        with self._lock:
            self._buffer.clear()

        Logger.info('AudioRecorder: Stopped')

    def __del__(self):
        self.stop()