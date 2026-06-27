"""Make bundled NVIDIA CUDA runtime DLLs discoverable on Windows.

CTranslate2 needs cuBLAS/cuDNN runtime DLLs at inference time. When those are
provided via the ``nvidia-cublas-cu12`` / ``nvidia-cudnn-cu12`` pip packages,
the DLLs live inside ``site-packages/nvidia/**/bin`` but are not on the DLL
search path. We register those directories with ``os.add_dll_directory`` before
faster-whisper / ctranslate2 is imported. No-op if the packages aren't present.
"""

import logging
import os
import sys

logger = logging.getLogger("localflow.cuda")


def register_cuda_dll_dirs() -> None:
    if os.name != "nt" or not hasattr(os, "add_dll_directory"):
        return

    # Frozen build: the NVIDIA DLLs are bundled next to the exe / in _internal.
    if getattr(sys, "frozen", False):
        for d in {os.path.dirname(sys.executable),
                  getattr(sys, "_MEIPASS", "")}:
            if d and os.path.isdir(d):
                try:
                    os.add_dll_directory(d)
                except Exception as exc:
                    logger.debug("Could not add frozen DLL dir %s: %s", d, exc)
        return

    try:
        import nvidia
    except Exception:
        return  # CPU-only install; nothing to register.

    # ``nvidia`` is a namespace package, so __file__ may be None; use __path__.
    roots = list(getattr(nvidia, "__path__", []) or [])
    added = 0
    for nvidia_root in roots:
        for root, _dirs, _files in os.walk(nvidia_root):
            if os.path.basename(root).lower() == "bin":
                try:
                    os.add_dll_directory(root)
                    added += 1
                except Exception as exc:
                    logger.debug("Could not add DLL dir %s: %s", root, exc)
    if added:
        logger.info("Registered %d NVIDIA CUDA DLL director(ies)", added)
