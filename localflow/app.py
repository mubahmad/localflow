"""LocalFlow application (v2).

Single hidden customtkinter root on the main thread owns all windows. Tray runs
on its own thread and marshals UI actions back via root.after. Single-instance
guard, first-run onboarding, optional update check.

``main()`` is invoked both by ``python -m localflow`` (via __main__.py) and by
the frozen entry script ``run_localflow.py``.
"""

import logging
import sys

import customtkinter as ctk

from . import autostart, paths
from .audio import AudioRecorder
from .config import load_config, save_config
from .controller import Controller
from .history import History
from .hotkey import HotkeyManager
from .logging_setup import setup_logging
from .notifications import Notifier
from .overlay import StatusOverlay
from .single_instance import SingleInstance
from .transcriber import Transcriber
from .tray import TrayIcon


class UIManager:
    """Owns the single root and lazily-created windows (main thread only)."""

    def __init__(self, root, ctx):
        self.root = root
        self.ctx = ctx
        self._settings = None
        self._history = None
        self._stats = None
        self._about = None

    def _alive(self, win):
        try:
            return win is not None and win.winfo_exists()
        except Exception:
            return False

    def open_settings(self):
        from .ui.app_window import SettingsWindow
        if self._alive(self._settings):
            self._settings.focus()
            return
        self._settings = SettingsWindow(self.root, self.ctx)
        self._settings.focus()

    def open_history(self):
        from .ui.history_window import HistoryWindow
        if self._alive(self._history):
            self._history.focus()
            return
        self._history = HistoryWindow(self.root, self.ctx.history, self.ctx.cfg)

    def open_stats(self):
        from .ui.stats_window import StatsWindow
        if self._alive(self._stats):
            self._stats.focus()
            return
        self._stats = StatsWindow(self.root, self.ctx.history)

    def open_about(self):
        from .ui.about_window import AboutWindow
        if self._alive(self._about):
            self._about.focus()
            return
        self._about = AboutWindow(self.root, self.ctx,
                                  on_replay_onboarding=self.open_onboarding)

    def open_onboarding(self):
        from .ui.onboarding import OnboardingWizard
        OnboardingWizard(self.root, self.ctx)


def main():
    # ---- single instance ----
    instance = SingleInstance()
    if not instance.acquire():
        print("LocalFlow is already running.")
        return

    setup_logging(None)
    logger = logging.getLogger("localflow")

    cfg = load_config()
    setup_logging(cfg)
    logger.info("Starting LocalFlow v2")

    # ---- root + theme ----
    ctk.set_appearance_mode(cfg["ui"].get("theme", "system"))
    root = ctk.CTk()
    root.withdraw()  # hidden controller root

    overlay = StatusOverlay(cfg, root)
    overlay.show_loading()

    notifier = Notifier(cfg)
    history = History()

    # ---- transcriber (slow) on a worker so the UI thread stays live ----
    transcriber_holder = {}

    def _build_transcriber():
        try:
            transcriber_holder["t"] = Transcriber(cfg)
        except Exception as exc:
            logger.error("Model load failed: %s", exc)
            transcriber_holder["error"] = exc

    import threading
    t_thread = threading.Thread(target=_build_transcriber, daemon=True)
    t_thread.start()
    t_thread.join()  # block startup until model ready (overlay already shown)

    if "error" in transcriber_holder:
        overlay.show_error("model load failed")
        notifier.notify("LocalFlow", "Model failed to load. See log.")
        transcriber = None
    else:
        transcriber = transcriber_holder["t"]
        overlay.hide()

    if transcriber is None:
        logger.warning("Running without a transcriber; open Settings to fix.")

    # ---- recorder, controller ----
    recorder = AudioRecorder(cfg)

    tray_holder = {}

    def _on_state_change(state, paused):
        tray = tray_holder.get("tray")
        if tray:
            root.after(0, lambda: tray.on_controller_state(state, paused))

    controller = Controller(
        cfg, recorder, transcriber, overlay,
        history=history, notifier=notifier,
        on_shutdown=lambda: root.after(0, _quit),
        on_state_change=_on_state_change,
    )
    recorder._on_max_reached = controller._on_max_reached

    # ---- settings context + UI manager ----
    from .ui.app_window import SettingsContext

    hotkeys = HotkeyManager(cfg, controller)

    def _apply_live():
        overlay.apply_config(cfg)
        recorder.min_seconds = float(cfg["audio"]["min_recording_seconds"])
        recorder.max_seconds = float(cfg["audio"]["max_recording_seconds"])
        notifier.cfg = cfg
        setup_logging(cfg)
        # Re-register the global hotkey so changes take effect without restart.
        try:
            hotkeys.restart()
        except Exception as exc:
            logger.warning("Hotkey re-register failed: %s", exc)

    ctx = SettingsContext(cfg, controller, history, notifier, _apply_live)
    ui = UIManager(root, ctx)

    # ---- hotkeys ----
    hotkeys.start()
    # Let the tray's Reload config also re-register hotkeys.
    controller._on_reload_extra = _apply_live

    # ---- tray ----
    def m(fn):
        return lambda: root.after(0, fn)

    tray = None
    if cfg.get("ui", {}).get("tray_icon", True):
        tray = TrayIcon(cfg, controller, {
            "open_settings": m(ui.open_settings),
            "open_history": m(ui.open_history),
            "open_stats": m(ui.open_stats),
            "restart": m(lambda: _restart()),
        })
        try:
            tray.start()
            tray_holder["tray"] = tray
        except Exception as exc:
            logger.warning("Tray failed: %s", exc)

    # ---- shutdown helpers ----
    def _quit():
        try:
            hotkeys.stop()
        except Exception:
            pass
        try:
            if tray and tray.icon:
                tray.icon.stop()
        except Exception:
            pass
        instance.release()
        root.quit()
        root.destroy()

    def _restart():
        import os
        logger.info("Restarting")
        _quit()
        if paths.is_frozen():
            os.startfile(sys.executable)
        else:
            os.execl(sys.executable, sys.executable, "-m", "localflow")

    # ---- single-instance show-flag poll ----
    def _poll_show_flag():
        if SingleInstance.consume_show_flag():
            ui.open_settings()
        root.after(1000, _poll_show_flag)

    root.after(1000, _poll_show_flag)

    # ---- first run / minimized ----
    if cfg["general"].get("first_run", True):
        root.after(300, ui.open_onboarding)
    elif not cfg["general"].get("start_minimized", True):
        root.after(300, ui.open_settings)
    else:
        notifier.notify("LocalFlow", "Running in the tray.")

    # ---- optional update check ----
    if cfg["general"].get("check_updates_on_launch") and cfg["general"].get("update_feed_url"):
        threading.Thread(target=_silent_update_check, args=(cfg, notifier),
                         daemon=True).start()

    logger.info("LocalFlow ready")
    try:
        root.mainloop()
    finally:
        logger.info("LocalFlow stopped")


def _silent_update_check(cfg, notifier):
    import json
    import urllib.request
    from . import __version__
    from .ui.about_window import _is_newer
    try:
        url = cfg["general"]["update_feed_url"]
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        latest = (data.get("tag_name") or "").lstrip("v")
        if latest and _is_newer(latest, __version__):
            notifier.notify("LocalFlow", f"Update available: {latest}")
    except Exception:
        pass


if __name__ == "__main__":
    main()
