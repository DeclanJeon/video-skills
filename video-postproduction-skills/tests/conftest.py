"""Shared test entry seam; absent modules fail explicit RED rather than collection."""
from importlib import import_module
import pytest


def require(module, name):
    try:
        loaded = import_module(f"postproduction.{module}")
    except ModuleNotFoundError as exc:
        pytest.fail(f"implementation module missing: {exc}")
    if not hasattr(loaded,name):
        pytest.fail(f"public contract missing: {module}.{name}")
    return getattr(loaded,name)


# Modules measured >=15s in the full run (2026-12-01): real Craft/ffmpeg native work.
# `pytest -m "not native"` is the fast loop (~2.5 min); the full suite stays the release gate.
NATIVE_MODULES = frozenset({
    "test_caption_master",
    "test_cli",
    "test_conditional_native",
    "test_delivery",
    "test_dependency_lineage",
    "test_effectcraft",
    "test_filmcraft",
    "test_finishing",
    "test_jobs",
    "test_loudness_master",
    "test_materialization",
    "test_native_guards",
    "test_native_text",
    "test_quality",
    "test_review_attribution",
    "test_review_finishing_binding",
    "test_review_finishing_packet",
    "test_review_progress",
    "test_soundcraft",
    "test_variant_delivery",
})


def pytest_collection_modifyitems(items):
    for item in items:
        if item.module.__name__ in NATIVE_MODULES:
            item.add_marker(pytest.mark.native)
