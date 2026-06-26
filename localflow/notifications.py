"""Toast notifications via winotify. No-ops when disabled."""

import logging

from . import paths

logger = logging.getLogger("localflow.notifications")


class Notifier:
    def __init__(self, cfg: dict):
        self.cfg = cfg

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.get("ui", {}).get("notifications", True))

    def notify(self, title: str, message: str = "") -> None:
        if not self.enabled:
            return
        try:
            from winotify import Notification

            icon = paths.asset_path("icon.ico")
            toast = Notification(
                app_id="LocalFlow",
                title=title,
                msg=message,
                icon=icon if icon else "",
            )
            toast.show()
        except Exception as exc:
            logger.debug("Toast failed (%s): %s / %s", exc, title, message)
