"""Provider-neutral motion-transfer contract (DES-60 §6). The core knows capabilities, never a provider.

A host adapter turns a `MotionTransferRequest` into a prepared call, submits it through an injected runner
and classifies the outcome. Credit approval and upload consent stay in the core/pipeline, in front of any
adapter: an adapter can only report `BLOCKED(user_action)`, never accept a consent dialog itself.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

Runner = Callable[[list], tuple]  # cmd -> (returncode, stdout, stderr)
_SECRET_KEYS = ("cookie", "token", "secret", "password", "authorization")


class NoModelError(RuntimeError):
    pass


class UnsupportedHost(ValueError):
    """The requested execution host has no adapter: never pretend to support it."""


@dataclass
class SubmitResult:
    status: str  # ok | FAIL | BLOCKED
    attempts: int
    result: dict = field(default_factory=dict)
    blocked: str | None = None  # cooldown | user_action | lock | credit_cap | recover_download


@dataclass(frozen=True)
class HostCapabilities:
    """Host-bound limits (DES-47: execution host facts, never a new provider id)."""
    host: str
    modes: tuple[str, ...]
    max_reference_images: int
    aspects: tuple[str, ...]
    min_gap_s: int
    prompt_single_line: bool
    source: str = "adapter_defaults"   # adapter_defaults | project_endpoint


@dataclass(frozen=True)
class MotionTransferRequest:
    mode: str                                  # video_edit (plate + refs) | i2v (first frame)
    prompt: str
    duration_s: float
    aspect: str
    motion_source: Path | None = None          # BoneDry/Three.js plate for video_edit
    first_frame: Path | None = None            # storyboard panel for i2v
    reference_images: tuple[Path, ...] = ()
    resolution: str = "720p"


@dataclass(frozen=True)
class PreparedCall:
    """What would be submitted, as a `sequence-generation-call/1` envelope (submitted=False)."""
    tool: str
    command: tuple[str, ...]
    arguments: dict[str, Any]

    def envelope(self) -> dict[str, Any]:
        return {"format": "sequence-generation-call/1", "tool": self.tool, "arguments": self.arguments,
                "call_sha256": call_digest(self.tool, self.arguments), "submitted": False}


def call_digest(tool: str, arguments: dict[str, Any]) -> str:
    """Same canonical form `production.adapters.audit_native` recomputes."""
    return hashlib.sha256(json.dumps({"tool": tool, "arguments": arguments}, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def scrub(value):
    if isinstance(value, dict):
        return {k: ("[redacted]" if any(s in k.lower() for s in _SECRET_KEYS) else scrub(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(scrub(v) for v in value)
    return value


class MotionTransferAdapter(Protocol):
    host: str

    def capabilities(self, project: Path | None = None) -> HostCapabilities: ...
    def preflight_items(self, which: Callable[[str], Any]) -> list[dict]: ...
    def validate(self, req: MotionTransferRequest, project: Path | None = None) -> list[str]: ...
    def resolve_model(self, run: Runner, req: MotionTransferRequest) -> str: ...
    def credits(self, run: Runner) -> int | None: ...
    def version(self, run: Runner) -> str: ...
    def prepare(self, req: MotionTransferRequest, *, model: str, max_credits: int | None, out_file: Path) -> PreparedCall: ...
    def submit(self, call: PreparedCall, *, runner: Runner, sleeper: Callable[[float], None]) -> SubmitResult: ...
    def recovery_hint(self, result: SubmitResult) -> str | None: ...
    def record_extra(self, version: str) -> dict: ...
    def default_runner(self, cmd: list) -> tuple: ...
