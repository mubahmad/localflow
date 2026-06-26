"""System tray icon for LocalFlow (v2).

Runs pystray on its own thread. Dynamic icon per state. Rich right-click menu
with live microphone and model submenus. UI-opening actions are marshalled to
the main thread via callbacks supplied by the app.
"""

import logging
import os

from PIL import Image, ImageDraw

from . import autostart, paths
from .audio import AudioRecorder
from .transcriber import AVAILABLE_MODELS, downloaded_models

logger = logging.getLogger("localflow.tray")

_STATE_COLORS = {
    "idle": "#5c9cff",
    "recording": "#ff5c5c",
    "transcribing": "#ffd24d",
    "paused": "#9aa0a6",
}
_STATE_LABEL = {
    "idle": "Ready",
    "recording": "Recording",
    "transcribing": "Transcribing",
    "paused": "Paused",
}


class TrayIcon:
    def __init__(self, cfg, controller, callbacks: dict):
        """callbacks: open_settings, open_history, open_stats, restart (each
        a zero-arg callable already marshalled to the main thread)."""
        self.cfg = cfg
        self.controller = controller
        self.cb = callbacks
        self.icon = None
        self._state = "idle"

    # ---- icon images ----

    def _make_image(self, state):
        # Prefer bundled asset; fall back to a drawn glyph.
        asset = paths.asset_path(f"tray_{state}.png")
        if os.path.exists(asset):
            try:
                return Image.open(asset)
            except Exception:
                pass
        color = _STATE_COLORS.get(state, "#5c9cff")
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([26, 12, 38, 38], radius=6, fill=color)
        d.arc([20, 24, 44, 48], start=0, end=180, fill=color, width=3)
        d.line([32, 48, 32, 54], fill=color, width=3)
        d.line([24, 54, 40, 54], fill=color, width=3)
        return img

    def set_state(self, state):
        self._state = state
        if self.icon:
            try:
                self.icon.icon = self._make_image(state)
                self.icon.title = f"LocalFlow — {_STATE_LABEL.get(state, '')}"
                self.icon.update_menu()
            except Exception as exc:
                logger.debug("Tray state update failed: %s", exc)

    def on_controller_state(self, state, paused):
        if paused:
            self.set_state("paused")
        else:
            self.set_state(state.lower())

    # ---- menu builders ----

    def _status_text(self, _item):
        if self.controller.paused:
            return "Status: Paused"
        return f"Status: {_STATE_LABEL.get(self._state, 'Ready')}"

    def _mic_action(self, idx):
        def action(icon, item):
            self.controller.switch_microphone(idx)
        return action

    def _mic_checked(self, idx):
        return lambda item: self.cfg["audio"]["input_device"] == idx

    def _mic_submenu(self):
        import pystray
        items = [pystray.MenuItem("Default", self._mic_action(None),
                                  checked=self._mic_checked(None), radio=True)]
        for dev in AudioRecorder.list_devices():
            idx = dev["index"]
            items.append(pystray.MenuItem(
                f"{idx}: {dev['name'][:32]}", self._mic_action(idx),
                checked=self._mic_checked(idx), radio=True))
        return pystray.Menu(*items)

    def _model_action(self, name):
        def action(icon, item):
            self.controller.switch_model(
                name, on_done=lambda: self.set_state(self._state))
        return action

    def _model_checked(self, name):
        return lambda item: self.cfg["transcription"]["model"] == name

    def _model_submenu(self):
        import pystray
        have = downloaded_models()
        items = []
        for name in AVAILABLE_MODELS:
            label = f"{name}{'' if name in have else '  (not downloaded)'}"
            items.append(pystray.MenuItem(
                label, self._model_action(name),
                checked=self._model_checked(name), radio=True))
        return pystray.Menu(*items)

    def _toggle_pause(self, _icon, _item):
        self.controller.toggle_pause()

    def _toggle_autostart(self, _icon, _item):
        new = not autostart.is_enabled()
        autostart.set_enabled(new)
        self.cfg["general"]["run_at_login"] = new

    def _open_log(self, _icon, _item):
        try:
            os.startfile(paths.log_file())
        except Exception as exc:
            logger.warning("Could not open log: %s", exc)

    def _reload(self, _icon, _item):
        self.controller.reload_config()

    def _quit(self, _icon, _item):
        if self.icon:
            self.icon.stop()
        self.controller.shutdown()

    def _build_menu(self):
        import pystray
        M = pystray.MenuItem
        return pystray.Menu(
            M(self._status_text, None, enabled=False),
            pystray.Menu.SEPARATOR,
            M("Pause dictation", self._toggle_pause,
              checked=lambda it: self.controller.paused),
            M("Microphone", self._mic_submenu()),
            M("Model", self._model_submenu()),
            pystray.Menu.SEPARATOR,
            M("Open Settings", lambda i, it: self.cb["open_settings"](),
              default=True),
            M("History", lambda i, it: self.cb["open_history"]()),
            M("Statistics", lambda i, it: self.cb["open_stats"]()),
            pystray.Menu.SEPARATOR,
            M("Run at login", self._toggle_autostart,
              checked=lambda it: autostart.is_enabled()),
            M("Reload config", self._reload),
            M("Open log file", self._open_log),
            M("Restart", lambda i, it: self.cb["restart"]()),
            M("Quit", self._quit),
        )

    def start(self):
        import threading
        import pystray
        self.icon = pystray.Icon(
            "LocalFlow", self._make_image("idle"), "LocalFlow — Ready",
            menu=self._build_menu(),
        )
        threading.Thread(target=self.icon.run, daemon=True).start()
        logger.info("Tray icon started")
