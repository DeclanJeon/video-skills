#!/usr/bin/env python3
"""Run the repository-local operator CLI without installing a package."""
from pathlib import Path
import sys

_SCRIPT_DIR = Path(__file__).resolve().parent
_PACKAGE_PARENT = _SCRIPT_DIR.parent

_current = sys.modules.get("production")
_current_file = getattr(_current, "__file__", None) if _current is not None else None
if _current_file and Path(_current_file).resolve() == Path(__file__).resolve():
    sys.modules.pop("production", None)

sys.path[:] = [part for part in sys.path if Path(part or ".").resolve() != _SCRIPT_DIR]
sys.path.insert(0, str(_PACKAGE_PARENT))

from production.cli import main

if __name__ == "__main__":
    main()
