"""Execution-host adapter registry (DES-60 §6.1). New host = `hosts/<name>.py` + endpoint data + contract tests."""
from __future__ import annotations

from previs_v2v.motion_transfer import MotionTransferAdapter, UnsupportedHost

DEFAULT_HOST = "gflow"
AVAILABLE = ("gflow",)   # real hosts (fake is test-only); planner suggests alternatives from here


def get_adapter(host: str | None = None) -> MotionTransferAdapter:
    name = (host or DEFAULT_HOST).strip().lower()
    if name == "gflow":
        from previs_v2v.hosts.gflow import GflowAdapter  # noqa: PLC0415
        return GflowAdapter()
    if name == "fake":
        from previs_v2v.hosts.fake import FakeAdapter  # noqa: PLC0415
        return FakeAdapter()
    raise UnsupportedHost(f"no motion-transfer adapter for host {name!r}; supported: gflow, fake")
