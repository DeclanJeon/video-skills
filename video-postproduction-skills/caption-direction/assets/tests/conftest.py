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
        if item.module.__name__ in EFFECTCRAFT_MODULES:
            item.add_marker(pytest.mark.skip(reason="effectcraft-cli absent (private renderer)"))
            continue
        # Parametrized renderer cases embed the value in a composite nodeid such as
        # [2-frames1-expected1-effectcraft], so substring matching on "[effectcraft]"
        # never fires. callspec.params is the authoritative parameter binding.
        callspec = getattr(item, "callspec", None)
        if callspec is not None and callspec.params.get("renderer") == "effectcraft":
            item.add_marker(pytest.mark.skip(reason="effectcraft-cli absent (private renderer)"))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    # Renderer selection is a runtime string deep inside fixtures, so static analysis cannot
    # know which tests reach the effectcraft path (module-level helpers, hardcoded 'effectcraft'
    # renderer arguments, mixed-renderer evidence tests). When the private renderer is absent the
    # honest outcome is a skip exactly where the wall is hit — not a failure, and the skip is
    # surfaced by the gate runner's skip accounting instead of hiding.
    try:
        return (yield)
    except Exception as exc:
        if shutil.which("effectcraft-cli") is None and "renderer_missing" in str(exc):
            pytest.skip("effectcraft-cli absent (private renderer)")
        raise
