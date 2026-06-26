"""Frozen-app entry point.

PyInstaller runs the given script as top-level ``__main__`` with no package, so
``localflow/__main__.py``'s relative imports fail when used directly. This thin
launcher imports the package normally and calls its main().
"""

from localflow.app import main

if __name__ == "__main__":
    main()
