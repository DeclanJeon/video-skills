"""Stage locks (DES-36 B4/B5) default ON. Legacy fixtures that build partial projects opt out
through CP2_STAGE_LOCK=off; tests marked ``stage_lock`` run with the lock enabled."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "stage_lock: run with the DES-36 stage locks enabled")
    config.addinivalue_line("markers", "credit_gate: run with the DES-36 credit gate enabled")
    # DES-61 D4-0b: optional measurement tools. A test that needs one is skipped when it is absent; the `unmeasured` paths always run.
    config.addinivalue_line("markers", "requires_mediapipe: needs a working mediapipe install (optional, not approved)")
    config.addinivalue_line("markers", "requires_librosa: needs librosa (optional, not approved)")


@pytest.fixture(autouse=True)
def _stage_lock_default(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("stage_lock"):
        monkeypatch.delenv("CP2_STAGE_LOCK", raising=False)
    else:
        monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    if request.node.get_closest_marker("credit_gate"):
        monkeypatch.delenv("CP2_CREDIT_GATE", raising=False)
    else:
        monkeypatch.setenv("CP2_CREDIT_GATE", "off")
