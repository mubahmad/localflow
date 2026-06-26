"""Microphone capture for LocalFlow.

Captures 16 kHz mono float32 directly into a numpy buffer via ``sounddevice``.
The stream callback only appends frames while ``recording`` is True. A hard cap
(``max_recording_seconds``) auto-stops runaway recordings and notifies the
controller.
"""

import logging
import threading

import numpy as np
import sounddevice as sd

logger = logging.getLogger("localflow.audio")


class AudioRecorder:
    def __init__(self, cfg: dict, on_max_reached=None):
        audio_cfg = cfg["audio"]
        self.sample_rate = int(audio_cfg["sample_rate"])
        self.channels = int(audio_cfg["channels"])
        self.device = audio_cfg["input_device"]
        self.max_seconds = float(audio_cfg["max_recording_seconds"])
        self.min_seconds = float(audio_cfg["min_recording_seconds"])

        # Callback invoked (from the audio thread) when the hard cap is hit.
        self._on_max_reached = on_max_reached

        self._frames: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._stream: sd.InputStream | None = None
        self.recording = False
        self._max_frames = int(self.max_seconds * self.sample_rate)
        self._fired_max = False
        self._rms = 0.0
        self._start_time = 0.0

    def _callback(self, indata, frames, time_info, status):
        if status:
            logger.debug("Audio stream status: %s", status)
        if not self.recording:
            return
        # Real-time RMS for the VU meter (0..1-ish).
        try:
            self._rms = float(np.sqrt(np.mean(np.square(indata))))
        except Exception:
            self._rms = 0.0
        with self._lock:
            self._frames.append(indata.copy())
            total = sum(len(f) for f in self._frames)
        if total >= self._max_frames and not self._fired_max:
            self._fired_max = True
            logger.warning("Max recording length reached; auto-stopping")
            if self._on_max_reached:
                # Delegate to controller; keep the audio thread snappy.
                threading.Thread(
                    target=self._on_max_reached, daemon=True
                ).start()

    def start(self) -> None:
        """Begin capturing audio. Raises on device failure."""
        with self._lock:
            self._frames = []
        self._fired_max = False
        try:
            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="float32",
                device=self.device,
                callback=self._callback,
            )
            self._stream.start()
            self.recording = True
            logger.debug("Audio capture started (device=%s)", self.device)
        except Exception as exc:
            logger.error("Failed to start audio capture: %s", exc)
            self.recording = False
            self._stream = None
            raise

    def stop(self) -> np.ndarray:
        """Stop capture and return the concatenated mono float32 array."""
        self.recording = False
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception as exc:
                logger.warning("Error closing audio stream: %s", exc)
            finally:
                self._stream = None

        with self._lock:
            if not self._frames:
                return np.zeros(0, dtype=np.float32)
            data = np.concatenate(self._frames, axis=0)
            self._frames = []

        # Flatten to mono shape [n].
        if data.ndim > 1:
            data = data.reshape(-1) if data.shape[1] == 1 else data.mean(axis=1)
        duration = len(data) / self.sample_rate
        logger.debug("Captured %.2fs of audio", duration)
        return data.astype(np.float32)

    def duration_of(self, audio: np.ndarray) -> float:
        return len(audio) / self.sample_rate if len(audio) else 0.0

    def current_rms(self) -> float:
        """Latest RMS level (for the overlay VU meter)."""
        return self._rms if self.recording else 0.0

    @staticmethod
    def list_devices() -> list[dict]:
        """Return input devices as [{'index': i, 'name': str}]."""
        devices = []
        try:
            for i, dev in enumerate(sd.query_devices()):
                if dev.get("max_input_channels", 0) > 0:
                    devices.append({"index": i, "name": dev.get("name", f"Device {i}")})
        except Exception as exc:
            logger.warning("Could not enumerate devices: %s", exc)
        return devices
