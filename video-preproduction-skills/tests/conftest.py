"""DES-36 stage locks default ON in production; legacy ledger fixtures register out of stage order,
so they run with CP2_STAGE_LOCK=off. Tests marked ``stage_lock`` keep the lock enabled."""
import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "stage_lock: run with the DES-36 stage locks enabled")
    config.addinivalue_line("markers", "credit_gate: run with the DES-36 credit gate enabled")


@pytest.fixture(autouse=True)
def _stage_lock_default(request, monkeypatch):
    if request.node.get_closest_marker("stage_lock"):
        monkeypatch.delenv("CP2_STAGE_LOCK", raising=False)
    else:
        monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    if request.node.get_closest_marker("credit_gate"):
        monkeypatch.delenv("CP2_CREDIT_GATE", raising=False)
    else:
        monkeypatch.setenv("CP2_CREDIT_GATE", "off")
