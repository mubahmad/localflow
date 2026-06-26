"""Configuration load / validate / auto-resolve for LocalFlow.

The default config (with comments) is written to disk on first run. Values are
validated; invalid values fall back to documented defaults with a logged
warning. Auto-resolution turns ``auto`` device/model/compute_type into concrete
values before the transcriber is built.
"""

import logging
import os

import yaml

from . import paths

logger = logging.getLogger("localflow.config")

# The exact default config text, with comments, written verbatim on first run.
DEFAULT_CONFIG_TEXT = """# ============================================================
#  LocalFlow configuration. Edit values; no code changes needed.
# ============================================================

audio:
  sample_rate: 16000          # Whisper requires 16 kHz. Do not change.
  channels: 1                 # mono
  input_device: null          # null = default mic; or integer index (see README)
  max_recording_seconds: 120
  min_recording_seconds: 0.3

activation:
  # >>> The final key combo is intentionally left for the user to decide. <<<
  # >>> Change ONLY the line(s) below to set it. This is the one open knob. <<<
  mode: "toggle"              # "toggle" | "hold"
  hotkey: "ctrl+alt+space"    # mode=toggle: press to start, press again to stop
  hold_key: "right ctrl"      # mode=hold:   hold to record, release to stop
  swallow: false              # if true, hotkey is not passed through to the OS

transcription:
  device: "auto"              # "auto" | "cuda" | "cpu"
  model: "auto"               # "auto" | explicit faster-whisper model name
  compute_type: "auto"        # "auto" | "float16" | "int8" | "int8_float16" | "float32"
  language: null              # null = auto-detect per utterance; or "en", "ar", ...
  beam_size: 5
  vad_filter: true            # faster-whisper internal silence filter
  initial_prompt: null        # optional bias text for domain vocabulary

cleanup:
  trim_whitespace: true
  collapse_spaces: true
  remove_fillers: true
  filler_words: ["um", "umm", "uh", "uhh", "erm", "hmm", "uh-huh"]
  capitalize_first: true
  custom_replacements:
    "code kitchen": "Code Kitchen"
  llm:
    enabled: false
    provider: "ollama"        # "ollama" | "anthropic" | "openai"
    endpoint: "http://localhost:11434/api/generate"
    model: "llama3.1:8b"
    system_prompt: "You clean up dictated text. Fix punctuation and obvious transcription errors. Do not add, remove, or rephrase content. Return only the cleaned text."

injection:
  method: "paste"             # "paste" (Unicode/Arabic safe) | "type"
  restore_clipboard: true
  paste_delay_ms: 50

ui:
  show_overlay: true
  overlay_position: "bottom_center"   # bottom_center | bottom_right | cursor | custom
  overlay_custom_xy: [0, 0]
  tray_icon: true
  theme: "system"             # system | light | dark
  accent_color: "#3B82F6"
  show_result_preview: false
  vu_meter: true
  notifications: true

general:
  start_minimized: true
  run_at_login: false
  first_run: true
  check_updates_on_launch: false
  update_feed_url: ""         # optional GitHub releases API URL

history:
  enabled: true
  retention_mode: "unlimited"  # unlimited | last_n | last_days
  retention_value: 0

vocabulary:
  snippets: {}                # "trigger phrase": "expansion"
  dictionary_terms: []        # bias terms compiled into initial_prompt

logging:
  level: "INFO"               # DEBUG | INFO | WARNING | ERROR
  file: "localflow.log"
  max_bytes: 1048576
  backup_count: 3
"""

# Parsed defaults, used for per-field fallback during validation.
DEFAULTS = yaml.safe_load(DEFAULT_CONFIG_TEXT)


def load_config(path: str | None = None) -> dict:
    """Load config, writing defaults first if it is missing.

    Defaults to ``paths.config_path()`` (``%APPDATA%\\LocalFlow``). Migrates a
    legacy config sitting next to the exe/repo on first run.
    """
    if path is None:
        paths.migrate_legacy_config()
        path = paths.config_path()
    if not os.path.exists(path):
        logger.info("Config not found; writing defaults to %s", path)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(DEFAULT_CONFIG_TEXT)
        except Exception as exc:
            logger.error("Failed to write default config: %s", exc)

    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
    except Exception as exc:
        logger.error("Failed to read config (%s); using built-in defaults", exc)
        raw = {}

    cfg = _validate(raw)
    _resolve_transcription(cfg)
    return cfg


def _deep_default(section: str, key: str):
    return DEFAULTS.get(section, {}).get(key)


def _coerce(section: dict, defaults: dict, sec_name: str, key: str, types) -> None:
    """Ensure ``section[key]`` is present and of an acceptable type.

    ``types`` is a type or tuple of types. Include ``type(None)`` to allow
    null. Numeric fields exclude ``bool`` unless ``bool`` is explicitly listed.
    """
    type_tuple = types if isinstance(types, tuple) else (types,)
    if key not in section:
        section[key] = defaults.get(key)
        return
    val = section[key]
    bool_allowed = bool in type_tuple
    valid = isinstance(val, type_tuple)
    if valid and isinstance(val, bool) and not bool_allowed:
        valid = False
    if valid:
        return
    logger.warning(
        "Invalid value for %s.%s (%r); using default %r",
        sec_name, key, val, defaults.get(key),
    )
    section[key] = defaults.get(key)


def _validate(raw: dict) -> dict:
    """Merge raw config over defaults and validate types section by section."""
    cfg = {}
    for section, default_section in DEFAULTS.items():
        provided = raw.get(section, {})
        if not isinstance(provided, dict):
            logger.warning("Section %r malformed; using defaults", section)
            provided = {}
        merged = dict(default_section)
        merged.update(provided)
        cfg[section] = merged

    a = cfg["audio"]
    _coerce(a, DEFAULTS["audio"], "audio", "sample_rate", int)
    _coerce(a, DEFAULTS["audio"], "audio", "channels", int)
    _coerce(a, DEFAULTS["audio"], "audio", "input_device", (int, type(None)))
    _coerce(a, DEFAULTS["audio"], "audio", "max_recording_seconds", (int, float))
    _coerce(a, DEFAULTS["audio"], "audio", "min_recording_seconds", (int, float))

    act = cfg["activation"]
    if act.get("mode") not in ("toggle", "hold"):
        logger.warning("Invalid activation.mode; defaulting to 'toggle'")
        act["mode"] = "toggle"
    _coerce(act, DEFAULTS["activation"], "activation", "hotkey", str)
    _coerce(act, DEFAULTS["activation"], "activation", "hold_key", str)
    _coerce(act, DEFAULTS["activation"], "activation", "swallow", bool)

    t = cfg["transcription"]
    if t.get("device") not in ("auto", "cuda", "cpu"):
        logger.warning("Invalid transcription.device; defaulting to 'auto'")
        t["device"] = "auto"
    _coerce(t, DEFAULTS["transcription"], "transcription", "model", str)
    _coerce(t, DEFAULTS["transcription"], "transcription", "compute_type", str)
    _coerce(t, DEFAULTS["transcription"], "transcription", "language", (str, type(None)))
    _coerce(t, DEFAULTS["transcription"], "transcription", "beam_size", int)
    _coerce(t, DEFAULTS["transcription"], "transcription", "vad_filter", bool)
    _coerce(t, DEFAULTS["transcription"], "transcription", "initial_prompt", (str, type(None)))

    inj = cfg["injection"]
    if inj.get("method") not in ("paste", "type"):
        logger.warning("Invalid injection.method; defaulting to 'paste'")
        inj["method"] = "paste"
    _coerce(inj, DEFAULTS["injection"], "injection", "restore_clipboard", bool)
    _coerce(inj, DEFAULTS["injection"], "injection", "paste_delay_ms", (int, float))

    ui = cfg["ui"]
    _coerce(ui, DEFAULTS["ui"], "ui", "show_overlay", bool)
    if ui.get("overlay_position") not in ("bottom_center", "bottom_right", "cursor", "custom"):
        logger.warning("Invalid ui.overlay_position; defaulting to 'bottom_center'")
        ui["overlay_position"] = "bottom_center"
    _coerce(ui, DEFAULTS["ui"], "ui", "tray_icon", bool)
    if ui.get("theme") not in ("system", "light", "dark"):
        logger.warning("Invalid ui.theme; defaulting to 'system'")
        ui["theme"] = "system"
    _coerce(ui, DEFAULTS["ui"], "ui", "accent_color", str)
    _coerce(ui, DEFAULTS["ui"], "ui", "show_result_preview", bool)
    _coerce(ui, DEFAULTS["ui"], "ui", "vu_meter", bool)
    _coerce(ui, DEFAULTS["ui"], "ui", "notifications", bool)
    if not (isinstance(ui.get("overlay_custom_xy"), list) and len(ui["overlay_custom_xy"]) == 2):
        ui["overlay_custom_xy"] = [0, 0]

    g = cfg["general"]
    _coerce(g, DEFAULTS["general"], "general", "start_minimized", bool)
    _coerce(g, DEFAULTS["general"], "general", "run_at_login", bool)
    _coerce(g, DEFAULTS["general"], "general", "first_run", bool)
    _coerce(g, DEFAULTS["general"], "general", "check_updates_on_launch", bool)
    _coerce(g, DEFAULTS["general"], "general", "update_feed_url", str)

    h = cfg["history"]
    _coerce(h, DEFAULTS["history"], "history", "enabled", bool)
    if h.get("retention_mode") not in ("unlimited", "last_n", "last_days"):
        logger.warning("Invalid history.retention_mode; defaulting to 'unlimited'")
        h["retention_mode"] = "unlimited"
    _coerce(h, DEFAULTS["history"], "history", "retention_value", int)

    v = cfg["vocabulary"]
    if not isinstance(v.get("snippets"), dict):
        v["snippets"] = {}
    if not isinstance(v.get("dictionary_terms"), list):
        v["dictionary_terms"] = []

    return cfg


def save_config(cfg: dict, path: str | None = None) -> None:
    """Persist the config dict back to disk as YAML."""
    if path is None:
        path = paths.config_path()
    try:
        with open(path, "w", encoding="utf-8") as fh:
            yaml.safe_dump(cfg, fh, sort_keys=False, allow_unicode=True)
        logger.info("Config saved to %s", path)
    except Exception as exc:
        logger.error("Failed to save config: %s", exc)


def _cuda_available() -> bool:
    """Detect CUDA by trying to build a tiny CTranslate2/whisper model on it.

    No torch dependency. Any failure means CUDA is unavailable.
    """
    try:
        from .cuda_paths import register_cuda_dll_dirs
        from .transcriber import ensure_model
        register_cuda_dll_dirs()
        from faster_whisper import WhisperModel

        # Use a real-file model dir (the bundled ctranslate2 can't open the
        # huggingface symlink cache). Download tiny if needed for the probe.
        local = ensure_model("tiny", allow_download=True)
        if not local:
            return False
        model = WhisperModel(local, device="cuda", compute_type="float16")
        # Construction alone can succeed even when the cuBLAS runtime needed for
        # inference is missing, so do a tiny real inference to truly confirm.
        import numpy as np
        model.transcribe(np.zeros(16000, dtype=np.float32))
        return True
    except Exception as exc:
        logger.info("CUDA not available (%s); will use CPU", exc)
        return False


def _resolve_transcription(cfg: dict) -> None:
    """Resolve auto device/model/compute_type into concrete values in place."""
    t = cfg["transcription"]
    device = t["device"]
    model = t["model"]
    compute_type = t["compute_type"]

    if device == "auto":
        device = "cuda" if _cuda_available() else "cpu"

    if model == "auto":
        model = "large-v3-turbo" if device == "cuda" else "small"

    if compute_type == "auto":
        compute_type = "float16" if device == "cuda" else "int8"

    t["device"] = device
    t["model"] = model
    t["compute_type"] = compute_type

    logger.info(
        "Resolved transcription: device=%s model=%s compute_type=%s",
        device, model, compute_type,
    )
