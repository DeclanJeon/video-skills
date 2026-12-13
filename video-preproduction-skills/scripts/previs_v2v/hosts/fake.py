"""Offline test host: proves the core runs end-to-end through an adapter that is not gflow (DES-60 §6.1)."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from previs_v2v.motion_transfer import (
    HostCapabilities, MotionTransferRequest, NoModelError, PreparedCall, Runner, SubmitResult,
)


class FakeAdapter:
    """`outcomes`: one entry per submit - "ok", "waf", "consent", "download", "fail" (last entry repeats)."""
    host = "fake"

    def __init__(self, outcomes: tuple[str, ...] = ("ok",), *, max_refs: int = 3, aspects: tuple[str, ...] = ("16:9", "9:16", "1:1"),
                 no_model: bool = False, credits: int | None = 1000):
        self.outcomes, self.max_refs, self.aspects, self.no_model, self._credits = list(outcomes), max_refs, aspects, no_model, credits
        self.submitted: list[PreparedCall] = []

    def capabilities(self, project: Path | None = None) -> HostCapabilities:
        return HostCapabilities(host=self.host, modes=("video_edit", "i2v"), max_reference_images=self.max_refs,
                                aspects=self.aspects, min_gap_s=0, prompt_single_line=False, source="adapter_defaults")

    def preflight_items(self, which: Callable) -> list[dict]:
        return [{"item": "fake-host", "status": "ok", "detail": "offline test adapter"}]

    def validate(self, req: MotionTransferRequest, project: Path | None = None) -> list[str]:
        problems = []
        if req.aspect not in self.aspects:
            problems.append(f"fake host does not support aspect {req.aspect}")
        if len(req.reference_images) > self.max_refs:
            problems.append(f"fake host accepts at most {self.max_refs} reference images")
        return problems

    def resolve_model(self, run: Runner, req: MotionTransferRequest) -> str:
        if self.no_model:
            raise NoModelError("fake host has no model for this request")
        return "fake-model"

    def credits(self, run: Runner) -> int | None:
        return self._credits

    def version(self, run: Runner) -> str:
        return "0.0-fake"

    def prepare(self, req: MotionTransferRequest, *, model: str, max_credits: int | None, out_file: Path) -> PreparedCall:
        args = {"model": model, "prompt": req.prompt, "references": [str(r) for r in (req.motion_source or req.first_frame, *req.reference_images) if r is not None],
                "duration_s": req.duration_s, "aspect": req.aspect, "out_file": str(out_file), "mode": req.mode,
                "motion_source": str(req.motion_source) if req.motion_source else None}
        return PreparedCall(tool=f"fake {req.mode}", command=("fake-host", req.mode, str(out_file)), arguments=args)

    def submit(self, call: PreparedCall, *, runner: Runner, sleeper: Callable[[float], None]) -> SubmitResult:
        self.submitted.append(call)
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        blocked = {"waf": "cooldown", "consent": "user_action", "download": "recover_download"}.get(outcome)
        if outcome == "ok":
            Path(call.arguments["out_file"]).write_bytes(b"fake generated clip")
            return SubmitResult("ok", 1, {"status": "ok"})
        if blocked:
            return SubmitResult("BLOCKED", 1, {"status": "fail"}, blocked)
        return SubmitResult("FAIL", 1, {"status": "fail", "error": {"title": "fake failure"}})

    def recovery_hint(self, result: SubmitResult) -> str | None:
        return "fake host: recover the finished clip from the fake job list; do not resubmit" if result.blocked == "recover_download" else None

    def record_extra(self, version: str) -> dict:
        return {}

    def default_runner(self, cmd: list) -> tuple:
        return 0, "", ""
