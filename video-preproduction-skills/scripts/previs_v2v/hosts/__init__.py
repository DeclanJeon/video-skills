"""Execution-host adapter registry (DES-60 §6.1, DES-81). New host = `hosts/<name>.py` + endpoint data + contract tests."""
from __future__ import annotations

from previs_v2v.motion_transfer import MotionTransferAdapter, UnsupportedHost

DEFAULT_HOST = "gflow"
AVAILABLE = ("gflow", "dreamina", "newtake")   # real hosts (fake is test-only); planner suggests alternatives from here


def get_adapter(host: str | None = None) -> MotionTransferAdapter:
    name = (host or DEFAULT_HOST).strip().lower()
    if name == "gflow":
        from previs_v2v.hosts.gflow import GflowAdapter  # noqa: PLC0415
        return GflowAdapter()
    if name in ("dreamina", "dreamina_canvas"):
        from previs_v2v.hosts.dreamina import DreaminaAdapter  # noqa: PLC0415
        return DreaminaAdapter()
    if name in ("newtake", "newtake_canvas"):
        from previs_v2v.hosts.newtake import NewtakeAdapter  # noqa: PLC0415
        return NewtakeAdapter()
    if name == "fake":
        from previs_v2v.hosts.fake import FakeAdapter  # noqa: PLC0415
        return FakeAdapter()
    raise UnsupportedHost(f"no motion-transfer adapter for host {name!r}; supported: {', '.join(AVAILABLE)}, fake")
