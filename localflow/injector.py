"""Text injection for LocalFlow.

Default method is clipboard paste (Unicode/Arabic/RTL safe). The prior
clipboard is restored afterwards if configured. A simulated-typing fallback
exists but can mangle RTL text and is not recommended.
"""

import logging
import time

import keyboard
import pyperclip

logger = logging.getLogger("localflow.injector")


def inject_text(text: str, cfg: dict) -> None:
    """Insert ``text`` into the focused application."""
    if not text:
        return

    inj = cfg.get("injection", {})
    method = inj.get("method", "paste")

    if method == "type":
        _inject_type(text)
        return

    _inject_paste(text, inj)


def _inject_paste(text: str, inj: dict) -> None:
    restore = inj.get("restore_clipboard", True)
    delay_ms = float(inj.get("paste_delay_ms", 50))

    prior = None
    if restore:
        try:
            prior = pyperclip.paste()
        except Exception as exc:
            logger.debug("Could not read prior clipboard (%s)", exc)
            prior = None

    try:
        pyperclip.copy(text)
        keyboard.send("ctrl+v")
        time.sleep(delay_ms / 1000.0)
    except Exception as exc:
        logger.error("Paste injection failed: %s", exc)
        raise
    finally:
        if restore and prior is not None:
            try:
                # Small delay so the paste consumes the clipboard first.
                time.sleep(delay_ms / 1000.0)
                pyperclip.copy(prior)
            except Exception as exc:
                logger.debug("Could not restore clipboard (%s)", exc)


def _inject_type(text: str) -> None:
    try:
        keyboard.write(text)
    except Exception as exc:
        logger.error("Type injection failed: %s", exc)
        raise
