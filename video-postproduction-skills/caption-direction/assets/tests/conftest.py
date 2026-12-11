"""Project-local imports; no installation or global registration."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
"""EffectCraft-dependent cases skip honestly when the private renderer is absent."""
import shutil

import pytest

EFFECTCRAFT_MODULES = frozenset({
    "test_effectcraft_render",
    "test_graphic_constraints",
    "test_graphic_text_layout",
    "test_motion_acceptance",
    "test_motion_capabilities",
})


def pytest_collection_modifyitems(items):
    if shutil.which("effectcraft-cli") is not None:
        return
    for item in items:
        if item.module.__name__ in EFFECTCRAFT_MODULES or "[effectcraft]" in item.nodeid:
            item.add_marker(pytest.mark.skip(reason="effectcraft-cli absent (private renderer)"))
