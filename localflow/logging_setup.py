"""Logging configuration for LocalFlow.

Wires a rotating file handler plus a console handler. Level is taken from the
config; falls back to INFO if anything is amiss. Never logs secrets, clipboard
contents, or transcripts at INFO+.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler

_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR"}


def setup_logging(cfg: dict | None = None) -> logging.Logger:
    """Configure the root logger and return the LocalFlow logger.

    Safe to call before the config is loaded (pass ``None`` for sensible
    defaults), and safe to call again afterwards to apply config values.
    """
    cfg = cfg or {}
    log_cfg = cfg.get("logging", {}) if isinstance(cfg, dict) else {}

    level_name = str(log_cfg.get("level", "INFO")).upper()
    if level_name not in _LEVELS:
        level_name = "INFO"
    level = getattr(logging, level_name)

    # Always log into the per-user logs directory, regardless of the bare
    # filename configured.
    try:
        from . import paths
        file_name = paths.log_file()
    except Exception:
        file_name = log_cfg.get("file", "localflow.log")
    max_bytes = int(log_cfg.get("max_bytes", 1_048_576))
    backup_count = int(log_cfg.get("backup_count", 3))

    root = logging.getLogger()
    root.setLevel(level)

    # Remove pre-existing handlers so repeated calls don't stack up.
    for handler in list(root.handlers):
        root.removeHandler(handler)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler(stream=sys.stdout)
    console.setFormatter(fmt)
    console.setLevel(level)
    root.addHandler(console)

    try:
        file_handler = RotatingFileHandler(
            file_name,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setFormatter(fmt)
        file_handler.setLevel(level)
        root.addHandler(file_handler)
    except Exception as exc:  # pragma: no cover - defensive
        root.warning("Could not create file log handler: %s", exc)

    return logging.getLogger("localflow")
