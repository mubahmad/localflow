"""Central path resolver for LocalFlow.

All user data lives outside the install directory:
  - data_dir()   -> %APPDATA%\\LocalFlow            (config, logs, history.db)
  - models_dir() -> %LOCALAPPDATA%\\LocalFlow\\models (downloaded weights)

Bundled assets resolve via sys._MEIPASS when frozen, else the repo ``assets/``.
On first run a legacy ``config.yaml`` next to the executable/repo is migrated
into data_dir() once.
"""

import logging
import os
import shutil
import sys

logger = logging.getLogger("localflow.paths")

_APP = "LocalFlow"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _ensure(path: str) -> str:
    os.makedirs(path, exist_ok=True)
    return path


def data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return _ensure(os.path.join(base, _APP))


def models_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return _ensure(os.path.join(base, _APP, "models"))


def logs_dir() -> str:
    return _ensure(os.path.join(data_dir(), "logs"))


def config_path() -> str:
    return os.path.join(data_dir(), "config.yaml")


def db_path() -> str:
    return os.path.join(data_dir(), "history.db")


def log_file() -> str:
    return os.path.join(logs_dir(), "localflow.log")


def _repo_root() -> str:
    # localflow/paths.py -> repo root is two levels up.
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def asset_path(name: str) -> str:
    """Resolve a bundled asset by filename."""
    if is_frozen():
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        candidate = os.path.join(base, "assets", name)
        if os.path.exists(candidate):
            return candidate
    return os.path.join(_repo_root(), "assets", name)


def exe_dir() -> str:
    if is_frozen():
        return os.path.dirname(sys.executable)
    return _repo_root()


def migrate_legacy_config() -> None:
    """Copy a legacy config.yaml next to the exe/repo into data_dir() once."""
    target = config_path()
    if os.path.exists(target):
        return
    legacy = os.path.join(exe_dir(), "config.yaml")
    if os.path.exists(legacy) and os.path.abspath(legacy) != os.path.abspath(target):
        try:
            shutil.copy2(legacy, target)
            logger.info("Migrated legacy config from %s", legacy)
        except Exception as exc:
            logger.warning("Could not migrate legacy config: %s", exc)
