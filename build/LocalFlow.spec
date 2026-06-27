# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for LocalFlow.

One-folder, windowed build. Model weights are NOT bundled (downloaded at
runtime into %LOCALAPPDATA%\\LocalFlow\\models). Assets are bundled under
``assets/`` and resolved via sys._MEIPASS in paths.py.
"""

import glob
import os
import site

from PyInstaller.utils.hooks import collect_all, collect_submodules

block_cipher = None

datas = [("../assets", "assets")]
binaries = []


def _nvidia_dlls():
    """Bundle NVIDIA cuBLAS/cuDNN/nvrtc runtime DLLs into the app root so the
    frozen ctranslate2 can load them for the CUDA path. No-op if the optional
    nvidia-* packages aren't installed (CPU-only build)."""
    found = []
    for sp in site.getsitepackages() + [site.getusersitepackages()]:
        root = os.path.join(sp, "nvidia")
        if not os.path.isdir(root):
            continue
        for dll in glob.glob(os.path.join(root, "**", "bin", "*.dll"),
                             recursive=True):
            found.append((dll, "."))  # place next to the exe / in _internal
    return found


binaries += _nvidia_dlls()
hiddenimports = [
    "customtkinter", "darkdetect", "winotify", "pystray", "PIL",
    "yaml", "sounddevice", "faster_whisper", "ctranslate2",
    "tokenizers", "huggingface_hub", "onnxruntime", "av",
]
# Ensure every localflow submodule (incl. lazily-imported UI windows) ships.
hiddenimports += collect_submodules("localflow")

# Collect package data/metadata that these libs need at runtime.
for pkg in ("customtkinter", "faster_whisper", "ctranslate2", "sounddevice",
            "av", "onnxruntime"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ["../run_localflow.py"],
    pathex=["../"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["torch", "tensorflow"],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="LocalFlow",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="../assets/icon.ico",
    version="version_info.txt",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="LocalFlow",
)
