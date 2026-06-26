"""Single-instance guard for LocalFlow.

Acquires a named Win32 mutex at startup. A second launch detects the existing
mutex, drops a flag file so the running instance opens Settings, then exits.
The running instance polls for that flag file on a 1s timer (see __main__).
"""

import ctypes
import logging
import os

from . import paths

logger = logging.getLogger("localflow.single_instance")

_MUTEX_NAME = "Global\\LocalFlow_SingleInstance_Mutex"
ERROR_ALREADY_EXISTS = 183


def _show_flag_path() -> str:
    return os.path.join(paths.data_dir(), ".show_settings")


class SingleInstance:
    def __init__(self):
        self._handle = None
        self.already_running = False

    def acquire(self) -> bool:
        """Return True if this is the first/only instance."""
        try:
            self._handle = ctypes.windll.kernel32.CreateMutexW(
                None, False, _MUTEX_NAME
            )
            last_error = ctypes.windll.kernel32.GetLastError()
            if last_error == ERROR_ALREADY_EXISTS:
                self.already_running = True
                self._signal_existing()
                return False
            return True
        except Exception as exc:
            logger.warning("Mutex check failed (%s); allowing launch", exc)
            return True

    def _signal_existing(self) -> None:
        try:
            with open(_show_flag_path(), "w", encoding="utf-8") as fh:
                fh.write("show")
        except Exception as exc:
            logger.debug("Could not write show flag: %s", exc)

    @staticmethod
    def consume_show_flag() -> bool:
        """Called by the running instance's timer; True if a show was requested."""
        path = _show_flag_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass
            return True
        return False

    def release(self) -> None:
        if self._handle:
            try:
                ctypes.windll.kernel32.ReleaseMutex(self._handle)
                ctypes.windll.kernel32.CloseHandle(self._handle)
            except Exception:
                pass
