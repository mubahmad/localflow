"""Run-at-login management via the HKCU Run registry key."""

import logging
import sys

from . import paths

logger = logging.getLogger("localflow.autostart")

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_VALUE_NAME = "LocalFlow"


def _target_command() -> str:
    if paths.is_frozen():
        return f'"{sys.executable}"'
    # Dev mode: launch the module via the venv python.
    return f'"{sys.executable}" -m localflow'


def is_enabled() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            winreg.QueryValueEx(key, _VALUE_NAME)
            return True
    except FileNotFoundError:
        return False
    except Exception as exc:
        logger.debug("autostart read failed: %s", exc)
        return False


def set_enabled(enabled: bool) -> None:
    import winreg
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            if enabled:
                winreg.SetValueEx(
                    key, _VALUE_NAME, 0, winreg.REG_SZ, _target_command()
                )
                logger.info("Enabled run-at-login")
            else:
                try:
                    winreg.DeleteValue(key, _VALUE_NAME)
                    logger.info("Disabled run-at-login")
                except FileNotFoundError:
                    pass
    except Exception as exc:
        logger.error("autostart write failed: %s", exc)
