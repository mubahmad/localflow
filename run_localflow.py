"""Frozen-app entry point.

PyInstaller runs the given script as top-level ``__main__`` with no package, so
``localflow/__main__.py``'s relative imports fail when used directly. This thin
launcher imports the package normally and calls its main().

It also repairs the standard streams: a windowed (``--noconsole``) PyInstaller
build has ``sys.stdout``/``sys.stderr`` set to ``None``, so any library that
writes to them (e.g. huggingface/tqdm download progress, logging's
StreamHandler) raises ``'NoneType' object has no attribute 'write'``. We point
them at a no-op stream and disable progress bars before anything imports.
"""

import os
import sys


class _NullStream:
    def write(self, *_):
        return 0

    def flush(self):
        pass

    def isatty(self):
        return False


if sys.stdout is None:
    sys.stdout = _NullStream()
if sys.stderr is None:
    sys.stderr = _NullStream()

# No interactive console -> suppress download progress bars that would write to
# streams (also keeps things quiet/faster).
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

from localflow.app import main

if __name__ == "__main__":
    main()
