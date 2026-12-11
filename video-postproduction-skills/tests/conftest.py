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
    # verified on the first CI full run (2026-12-11): these drive the real Craft toolchain
    # through test_effectcraft.setup or /usr/bin copies, or assert facts about the dev host —
    # they are native integration by the marker's own definition.
    "test_environment",
    "test_native_smoke",
    "test_publication_faults",
    "test_review_audio_profile",
    "test_review_portable_driver",
    "test_review_portable_smoke",
    "test_scoped_backend",
})


CRAFT_CLIS = ("filmcraft-cli", "effectcraft-cli", "soundcraft-cli")


def _craft_absent() -> list[str]:
    import shutil
    return [cli for cli in CRAFT_CLIS if shutil.which(cli) is None]


def pytest_collection_modifyitems(items):
    # native modules are real Craft integration by definition (pyproject markers). When the
    # private Craft toolchain is entirely absent — a public CI runner — they cannot measure
    # anything and skip honestly instead of erroring; the gate runner surfaces the skip count.
    # Machines with a partial toolchain keep the previous behaviour so gaps stay visible.
    missing = _craft_absent()
    skip_native = len(missing) == len(CRAFT_CLIS)
    for item in items:
        if item.module.__name__ in NATIVE_MODULES:
            item.add_marker(pytest.mark.native)
            if skip_native:
                item.add_marker(pytest.mark.skip(reason="private Craft toolchain absent (native integration)"))
