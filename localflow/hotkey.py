"""Global hotkey management for LocalFlow.

Uses the ``keyboard`` library's listener thread. In toggle mode the configured
hotkey flips recording on/off; in hold mode the hold key starts on key-down and
stops on key-up. Callbacks delegate to the controller immediately.
"""

import logging

import keyboard

logger = logging.getLogger("localflow.hotkey")


class HotkeyManager:
    def __init__(self, cfg: dict, controller):
        self.cfg = cfg
        self.controller = controller
        self._handles = []
        self._read_cfg()

    def _read_cfg(self):
        act = self.cfg["activation"]
        self.mode = act["mode"]
        self.hotkey = act["hotkey"]
        self.hold_key = act["hold_key"]
        self.swallow = bool(act.get("swallow", False))

    def restart(self) -> None:
        """Re-read config and re-register so hotkey changes apply immediately."""
        self.stop()
        self._read_cfg()
        self.start()
        logger.info("Hotkeys re-registered (mode=%s, hotkey=%s, hold=%s)",
                    self.mode, self.hotkey, self.hold_key)

    def start(self) -> None:
        """Register hotkeys. Logs (does not crash) on failure."""
        try:
            if self.mode == "toggle":
                handle = keyboard.add_hotkey(
                    self.hotkey,
                    self._on_toggle,
                    suppress=self.swallow,
                )
                self._handles.append(handle)
                logger.info("Registered toggle hotkey: %s", self.hotkey)
            else:
                keyboard.on_press_key(
                    self.hold_key, self._on_hold_down, suppress=self.swallow
                )
                keyboard.on_release_key(
                    self.hold_key, self._on_hold_up, suppress=self.swallow
                )
                self._held = False
                logger.info("Registered hold key: %s", self.hold_key)
        except Exception as exc:
            logger.error("Failed to register hotkey(s): %s", exc)

    def _on_toggle(self):
        try:
            self.controller.toggle()
        except Exception as exc:
            logger.error("Toggle callback error: %s", exc)

    def _on_hold_down(self, _event):
        # on_press_key fires repeatedly while held; guard with a flag.
        if getattr(self, "_held", False):
            return
        self._held = True
        try:
            self.controller.start()
        except Exception as exc:
            logger.error("Hold-down callback error: %s", exc)

    def _on_hold_up(self, _event):
        self._held = False
        try:
            self.controller.stop()
        except Exception as exc:
            logger.error("Hold-up callback error: %s", exc)

    def stop(self) -> None:
        try:
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        try:
            keyboard.unhook_all()
        except Exception:
            pass
