"""External optional analysis/TTS tool adapters, execution-tier aware.

This is NOT the postproduction native backend registry
(`video-postproduction-skills/postproduction/backend_registry.py`), which dispatches
qualified internal work domains. This package probes and wraps *external* tools:
ffmpeg analysis helpers, optional ML CLIs, cloud TTS, remote GPU workers.

Locked decisions (spec 2026-12-08-execution-backends-and-e2e-routes-design.md):
- the laptop orchestrates only; heavy inference never runs locally
  (`local-cpu` tier is for lightweight tools — a heavy model here is a contract violation)
- the canonical chain must complete with ffmpeg alone; optional adapters degrade
  gracefully: an uninstalled adapter is `available=False`, never an error
- every adapter output that can cut or alter media is a proposal and starts unadopted
"""
from __future__ import annotations

import shutil
import importlib.util
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = ROOT / "references" / "backend-registry.yaml"
TIERS = ("cloud-api", "remote-gpu", "local-shell", "local-cpu")
STATUSES = ("active", "omitted", "evaluation_pending")


@dataclass(frozen=True)
class Backend:
    name: str
    kind: str           # analysis | tts
    tier: str           # cloud-api | remote-gpu | local-shell | local-cpu
    provides: str
    canonical: bool
    probe_type: str     # command | import | none
    probe_target: str
    install_hint: str
    status: str = "active"
    omission_reason: str | None = None

    def probe(self) -> dict:
        """Report availability only. Uninstalled optional adapters are never errors."""
        if self.status == "omitted":
            return {"name": self.name, "available": False, "status": "omitted",
                    "omission_reason": self.omission_reason, "tier": self.tier}
        available = True
        detail = "no probe required"
        if self.probe_type == "command":
            available = shutil.which(self.probe_target) is not None
            detail = f"command `{self.probe_target}` {'found' if available else 'not on PATH'}"
        elif self.probe_type == "import":
            available = importlib.util.find_spec(self.probe_target) is not None
            detail = f"module `{self.probe_target}` {'importable' if available else 'not installed'}"
        report = {"name": self.name, "available": available, "status": self.status,
                  "tier": self.tier, "kind": self.kind, "provides": self.provides,
                  "canonical": self.canonical, "detail": detail}
        if not available and not self.canonical:
            report["fallback"] = "chain continues degraded; install only if needed: " + self.install_hint
        return report


def load_registry(path: Path = REGISTRY_PATH) -> list[Backend]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    out: list[Backend] = []
    for entry in data["backends"]:
        probe = entry.get("probe") or {}
        backend = Backend(
            name=entry["name"], kind=entry["kind"], tier=entry["tier"],
            provides=entry["provides"], canonical=bool(entry.get("canonical")),
            probe_type=probe.get("type", "none"), probe_target=probe.get("target", ""),
            install_hint=entry.get("install_hint", ""),
            status=entry.get("status", "active"),
            omission_reason=entry.get("omission_reason"),
        )
        if backend.tier not in TIERS:
            raise ValueError(f"{backend.name}: unknown tier {backend.tier}")
        if backend.status == "omitted" and not backend.omission_reason:
            raise ValueError(f"{backend.name}: omitted backends require an omission_reason")
        out.append(backend)
    return out


def by_name(name: str, path: Path = REGISTRY_PATH) -> Backend:
    for backend in load_registry(path):
        if backend.name == name:
            return backend
    raise KeyError(f"backend not in registry: {name}")


def probe_all(path: Path = REGISTRY_PATH) -> list[dict]:
    return [backend.probe() for backend in load_registry(path)]


def heavy_local_violations(path: Path = REGISTRY_PATH) -> list[str]:
    """A heavy-inference model must not be declared local-cpu/local-shell canonical (locked decision)."""
    problems: list[str] = []
    heavy_hints = ("whisperx", "rife", "voxcpm", "mimvox")
    for backend in load_registry(path):
        if any(h in backend.name for h in heavy_hints) and backend.tier in ("local-cpu", "local-shell") and backend.status == "active":
            problems.append(f"{backend.name}: heavy inference must be remote-gpu or cloud-api, not {backend.tier}")
    return problems
