"""Controller state machine for LocalFlow.

Owns the IDLE -> RECORDING -> TRANSCRIBING -> IDLE state machine, the state
lock, and the paused flag. Transcription + cleanup + injection run on a daemon
worker thread so the hotkey/UI never block. Also records history and exposes
live model/device/mic switching for the UI and tray.
"""

import logging
import threading

from . import cleaner, injector

logger = logging.getLogger("localflow.controller")

IDLE = "IDLE"
RECORDING = "RECORDING"
TRANSCRIBING = "TRANSCRIBING"


class Controller:
    def __init__(self, cfg, recorder, transcriber, overlay,
                 history=None, notifier=None, on_shutdown=None,
                 on_state_change=None):
        self.cfg = cfg
        self.recorder = recorder
        self.transcriber = transcriber
        self.overlay = overlay
        self.history = history
        self.notifier = notifier
        self._on_shutdown = on_shutdown
        self._on_state_change = on_state_change

        self.state = IDLE
        self.paused = False
        self._lock = threading.Lock()

    def _set_state(self, state):
        self.state = state
        if self._on_state_change:
            try:
                self._on_state_change(state, self.paused)
            except Exception:
                pass

    # ---- activation entry points (called from hotkey thread) ----

    def toggle(self):
        with self._lock:
            if self.paused:
                logger.debug("Toggle ignored: paused")
                return
            if self.state == IDLE:
                self._start_recording_locked()
            elif self.state == RECORDING:
                self._stop_recording_locked()
            else:
                logger.debug("Toggle ignored: state=%s", self.state)

    def start(self):
        with self._lock:
            if self.paused:
                return
            if self.state == IDLE:
                self._start_recording_locked()

    def stop(self):
        with self._lock:
            if self.state == RECORDING:
                self._stop_recording_locked()

    # ---- locked transitions ----

    def _start_recording_locked(self):
        try:
            self.recorder.start()
        except Exception as exc:
            logger.error("Could not start recording: %s", exc)
            self.overlay.show_error("mic error")
            self._set_state(IDLE)
            return
        self._set_state(RECORDING)
        self.overlay.show_recording(level_provider=self.recorder.current_rms)
        logger.debug("State -> RECORDING")

    def _stop_recording_locked(self):
        self._set_state(TRANSCRIBING)
        self.overlay.show_transcribing()
        logger.debug("State -> TRANSCRIBING")
        worker = threading.Thread(target=self._process, daemon=True)
        worker.start()

    def _on_max_reached(self):
        """Invoked from the audio layer when max_recording_seconds is hit."""
        with self._lock:
            if self.state == RECORDING:
                self._stop_recording_locked()

    # ---- worker thread ----

    def _process(self):
        try:
            audio = self.recorder.stop()
            duration = self.recorder.duration_of(audio)

            if duration < self.recorder.min_seconds:
                logger.debug(
                    "Discarding short utterance (%.2fs < %.2fs)",
                    duration, self.recorder.min_seconds,
                )
                self.overlay.hide()
                return

            text = self.transcriber.transcribe(audio)
            language = self.transcriber.last_language
            text = cleaner.clean_text(text, self.cfg)

            if not text:
                logger.debug("Empty transcript; nothing to inject")
                self.overlay.hide()
                return

            injector.inject_text(text, self.cfg)

            if self.cfg.get("ui", {}).get("show_result_preview"):
                self.overlay.show_result_preview(text)
            else:
                self.overlay.hide()

            self._record_history(text, language, duration)
        except Exception as exc:
            logger.error("Processing failed: %s", exc)
            self.overlay.show_error()
        finally:
            with self._lock:
                self._set_state(IDLE)
                logger.debug("State -> IDLE")

    def _record_history(self, text, language, duration):
        if not self.history or not self.cfg.get("history", {}).get("enabled", True):
            return
        try:
            target_app = _foreground_window_title()
            self.history.add(text, language=language, duration_s=duration,
                             target_app=target_app)
            h = self.cfg.get("history", {})
            self.history.apply_retention(
                h.get("retention_mode", "unlimited"),
                int(h.get("retention_value", 0)),
            )
        except Exception as exc:
            logger.warning("Could not record history: %s", exc)

    # ---- tray / UI actions ----

    def toggle_pause(self):
        with self._lock:
            self.paused = not self.paused
            self._set_state(self.state)  # re-emit so UI updates paused flag
        logger.info("Paused" if self.paused else "Resumed")
        if self.paused:
            self.overlay.show_state("⏸ Paused", auto_hide_ms=1500)

    def set_paused(self, value: bool):
        with self._lock:
            self.paused = bool(value)
            self._set_state(self.state)

    def reload_config(self):
        from .config import load_config

        new_cfg = load_config()
        for section in ("cleanup", "injection", "ui", "general", "history",
                        "vocabulary"):
            self.cfg[section] = new_cfg[section]
        logger.info("Config reloaded (live sections applied)")
        self.overlay.apply_config(self.cfg)
        extra = getattr(self, "_on_reload_extra", None)
        if extra:
            try:
                extra()
            except Exception as exc:
                logger.warning("reload extra hook failed: %s", exc)
        self.overlay.show_state("Config reloaded", auto_hide_ms=1500)

    def switch_microphone(self, device_index):
        """Switch input device live (applied on next recording)."""
        self.cfg["audio"]["input_device"] = device_index
        self.recorder.device = device_index
        logger.info("Microphone switched to device %s", device_index)

    def switch_model(self, model_name, on_done=None):
        """Reload the transcriber on a worker thread with a new model."""
        def _work():
            from .transcriber import Transcriber
            self.overlay.show_loading()
            if self.notifier:
                self.notifier.notify("LocalFlow", f"Loading model {model_name}…")
            try:
                self.cfg["transcription"]["model"] = model_name
                new_t = Transcriber(self.cfg)
                self.transcriber = new_t
                logger.info("Model switched to %s", model_name)
                if self.notifier:
                    self.notifier.notify("LocalFlow", f"Model {model_name} ready")
            except Exception as exc:
                logger.error("Model switch failed: %s", exc)
                self.overlay.show_error("model load failed")
                if self.notifier:
                    self.notifier.notify("LocalFlow", "Model load failed")
            finally:
                self.overlay.hide()
                if on_done:
                    on_done()

        threading.Thread(target=_work, daemon=True).start()

    def shutdown(self):
        logger.info("Shutting down")
        if self._on_shutdown:
            self._on_shutdown()


def _foreground_window_title():
    """Best-effort foreground window title (Windows). None on failure."""
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value or None
    except Exception:
        return None
