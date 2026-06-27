"""faster-whisper wrapper for LocalFlow.

Models are downloaded as REAL FILES into a plain per-model directory and loaded
from that path. We deliberately avoid the huggingface symlink cache: the
PyInstaller-bundled ctranslate2 cannot open huggingface's symlinked model.bin
("Unable to open file 'model.bin'"), while real files load fine.

The model is constructed once at startup; if a CUDA load/inference fails we fall
back to CPU/int8. Transcription returns a single stripped string.
"""

import logging
import os
import time

import numpy as np

logger = logging.getLogger("localflow.transcriber")

# Known faster-whisper model names offered in the UI.
AVAILABLE_MODELS = [
    "tiny", "tiny.en", "base", "base.en", "small", "small.en",
    "medium", "medium.en", "large-v3", "large-v3-turbo", "distil-large-v3",
]


def _repo_id(name: str) -> str:
    if name.startswith("distil"):
        return f"Systran/faster-{name}"          # distil-large-v3
    return f"Systran/faster-whisper-{name}"


def model_local_dir(name: str) -> str:
    """Plain directory (real files) for a model, e.g. models\\real\\small."""
    from . import paths
    return os.path.join(paths.models_dir(), "real", name)


def _is_complete(local_dir: str) -> bool:
    mb = os.path.join(local_dir, "model.bin")
    try:
        return os.path.isfile(mb) and os.path.getsize(mb) > 0
    except OSError:
        return False


def downloaded_models() -> set[str]:
    """Models whose real weights are fully present locally."""
    return {n for n in AVAILABLE_MODELS if _is_complete(model_local_dir(n))}


def ensure_model(name: str, allow_download: bool = True) -> str | None:
    """Return a local directory with real model files, downloading if needed.

    Returns None if the model isn't present and download isn't allowed/fails.
    """
    local = model_local_dir(name)
    if _is_complete(local):
        return local
    if not allow_download:
        return None

    from huggingface_hub import snapshot_download

    os.makedirs(local, exist_ok=True)
    logger.info("Downloading model %s (real files) -> %s", name, local)
    kwargs = dict(
        repo_id=_repo_id(name),
        local_dir=local,
        allow_patterns=["*.bin", "*.json", "*.txt"],
    )
    try:
        # Older huggingface_hub honors this kwarg; newer always copies real files.
        snapshot_download(local_dir_use_symlinks=False, **kwargs)
    except TypeError:
        snapshot_download(**kwargs)

    # Some hub versions still place a symlink in local_dir; realize it.
    _realize_symlinks(local)
    return local if _is_complete(local) else None


def _realize_symlinks(local_dir: str) -> None:
    """Replace any symlinks in local_dir with real file copies."""
    import shutil
    try:
        for entry in os.listdir(local_dir):
            p = os.path.join(local_dir, entry)
            if os.path.islink(p):
                target = os.path.realpath(p)
                os.remove(p)
                shutil.copy2(target, p)
                logger.debug("Realized symlink %s", entry)
    except Exception as exc:
        logger.debug("Symlink realize pass failed: %s", exc)


class Transcriber:
    def __init__(self, cfg: dict):
        from .cuda_paths import register_cuda_dll_dirs
        register_cuda_dll_dirs()
        from faster_whisper import WhisperModel

        self.last_language = None
        t = cfg["transcription"]
        self.language = t["language"]
        self.beam_size = int(t["beam_size"])
        self.vad_filter = bool(t["vad_filter"])
        self.initial_prompt = t["initial_prompt"]

        device = t["device"]
        model_name = t["model"]
        compute_type = t["compute_type"]

        # Resolve any remaining "auto" values (e.g. when set live from the UI,
        # which bypasses config._resolve_transcription).
        if device == "auto":
            from .config import _cuda_available
            device = "cuda" if _cuda_available() else "cpu"
        if model_name == "auto":
            model_name = "large-v3-turbo" if device == "cuda" else "small"
        if compute_type == "auto":
            compute_type = "float16" if device == "cuda" else "int8"

        # Get a real-file local directory (downloads if missing).
        local_dir = ensure_model(model_name, allow_download=True)
        if local_dir is None:
            raise RuntimeError(f"Could not obtain model '{model_name}'")

        def _load(dev, ctype):
            return WhisperModel(local_dir, device=dev, compute_type=ctype)

        try:
            self.model = _load(device, compute_type)
            self.device, self.compute_type = device, compute_type
            logger.info("Loaded model %s on %s (%s)",
                        model_name, device, compute_type)
            return
        except Exception as exc:
            logger.warning("Model load on %s/%s failed: %s; trying cpu/int8",
                           device, compute_type, exc)

        self.model = _load("cpu", "int8")
        self.device, self.compute_type = "cpu", "int8"
        logger.info("Loaded model %s on cpu (int8)", model_name)

    def transcribe(self, audio: np.ndarray) -> str:
        """Transcribe a mono float32 numpy array into a stripped string."""
        if audio is None or len(audio) == 0:
            return ""
        start = time.time()
        segments, info = self.model.transcribe(
            audio,
            language=self.language,
            beam_size=self.beam_size,
            vad_filter=self.vad_filter,
            initial_prompt=self.initial_prompt,
        )
        text = "".join(segment.text for segment in segments).strip()
        self.last_language = getattr(info, "language", None)
        logger.debug("Transcription took %.2fs (lang=%s)",
                     time.time() - start, self.last_language)
        return text
