"""Newtake MCP host adapter for previs_v2v motion transfer (DES-60 §6, DES-81).

Produces verified `mcp:newtake/create_node` envelopes conforming to Newtake's real tool schema.
Because MCP tools cannot be invoked directly from a standalone subprocess, `default_runner`
returns `BLOCKED(user_action)` with instructions to dispatch the prepared envelope via the
active MCP host — never faking a paid run.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable

from previs_v2v.motion_transfer import (
    HostCapabilities, MotionTransferRequest, PreparedCall, Runner, SubmitResult, scrub as _scrub,
)

DEFAULT_ENDPOINT = {
    "max_reference_images": 6,
    "aspects": ["9:16", "16:9", "1:1", "4:3", "3:4", "21:9"],
    "min_gap_s": 0,
    "prompt_single_line": False,
    "modes": ["video_edit", "i2v"],
}


def _load_endpoint(project: Path | None) -> tuple[dict, str]:
    if project is not None:
        path = Path(project) / "model-facts" / "hosts" / "newtake.json"
        if path.is_file():
            try:
                return {**DEFAULT_ENDPOINT, **json.loads(path.read_text(encoding="utf-8"))}, "project_endpoint"
            except ValueError:
                pass
    return dict(DEFAULT_ENDPOINT), "adapter_defaults"


def _idempotency_key(stem: str, model: str, prompt: str) -> str:
    digest = hashlib.sha256(f"{stem}|{model}|{prompt}".encode("utf-8")).hexdigest()[:12]
    safe = "".join(ch if (ch.isalnum() or ch in "._:-") else "-" for ch in stem).strip("-") or "clip"
    return f"previs-{safe}-{digest}"


class NewtakeAdapter:
    host = "newtake"

    def capabilities(self, project: Path | None = None) -> HostCapabilities:
        data, source = _load_endpoint(project)
        return HostCapabilities(
            host=self.host,
            modes=tuple(data["modes"]),
            max_reference_images=int(data["max_reference_images"]),
            aspects=tuple(data["aspects"]),
            min_gap_s=int(data["min_gap_s"]),
            prompt_single_line=bool(data["prompt_single_line"]),
            source=source,
        )

    def preflight_items(self, which: Callable) -> list[dict]:
        return [{
            "item": "newtake_mcp",
            "status": "manual",
            "detail": "dispatch prepared `mcp:newtake/create_node` envelope through active MCP host",
        }]

    def validate(self, req: MotionTransferRequest, project: Path | None = None) -> list[str]:
        caps = self.capabilities(project)
        problems: list[str] = []
        if req.mode not in caps.modes:
            problems.append(f"newtake does not support mode {req.mode}")
        if req.aspect not in caps.aspects:
            problems.append(f"newtake supports aspects {', '.join(caps.aspects)}, not {req.aspect}")
        if len(req.reference_images) > caps.max_reference_images:
            problems.append(f"newtake accepts at most {caps.max_reference_images} reference images")
        if req.mode == "video_edit" and req.motion_source is None:
            problems.append("newtake video_edit requires motion_source")
        if req.mode == "i2v" and req.first_frame is None:
            problems.append("newtake i2v requires first_frame")
        return problems

    def resolve_model(self, run: Runner, req: MotionTransferRequest) -> str:
        explicit = getattr(req, "model", None)
        if isinstance(explicit, str) and explicit.strip():
            return explicit.strip()
        if run is not None:
            try:
                rc, out, _ = run(["newtake-models"])
                if rc == 0 and out:
                    data = json.loads(out)
                    if isinstance(data, dict) and isinstance(data.get("models"), list) and data["models"]:
                        first = data["models"][0]
                        mid = first.get("id") or first.get("model") if isinstance(first, dict) else None
                        if isinstance(mid, str) and mid.strip():
                            return mid.strip()
            except Exception:  # noqa: BLE001
                pass
        return "seedance-2.0"

    def credits(self, run: Runner) -> int | None:
        return None

    def version(self, run: Runner) -> str:
        return "mcp-schema/create_node"

    def prepare(self, req: MotionTransferRequest, *, model: str, max_credits: int | None, out_file: Path) -> PreparedCall:
        dur_s = max(3, int(round(float(req.duration_s))))
        params_obj: dict[str, Any] = {
            "aspectRatio": req.aspect,
            "duration": dur_s,
        }
        if req.resolution is not None:
            params_obj["resolution"] = req.resolution
        args: dict[str, Any] = {
            "name": out_file.stem,
            "nodeType": "video",
            "model": model,
            "prompt": req.prompt,
            "idempotencyKey": _idempotency_key(out_file.stem, model, req.prompt),
            "params": params_obj,
            "run": False,
        }
        project_id = getattr(req, "project_id", None)
        if isinstance(project_id, str) and project_id.strip():
            args["projectId"] = project_id.strip()
        if req.mode == "video_edit":
            args["intent"] = "edit"
            left = [str(r) for r in (req.motion_source, *req.reference_images) if r is not None]
            if left:
                args["left"] = left
        elif req.reference_images:
            args["intent"] = "reference"
            args["left"] = [str(r) for r in (req.first_frame, *req.reference_images) if r is not None]
        else:
            args["intent"] = "generate"
            if req.first_frame is not None:
                args["startFrameNode"] = str(req.first_frame)
        envelope_json = json.dumps({"tool": "mcp:newtake/create_node", "arguments": args}, ensure_ascii=False)
        return PreparedCall(
            tool="mcp:newtake/create_node",
            command=("mcp-envelope", "newtake", "create_node", envelope_json),
            arguments=args,
        )

    def submit(self, call: PreparedCall, *, runner: Runner, sleeper: Callable[[float], None]) -> SubmitResult:
        rc, stdout, _ = runner(list(call.command))
        try:
            data = _scrub(json.loads(stdout)) if stdout else {}
        except (json.JSONDecodeError, TypeError):
            data = {}
        if rc == 0 and isinstance(data, dict) and data.get("status") == "ok":
            return SubmitResult("ok", 1, data)
        if rc == 3 or (isinstance(data, dict) and data.get("reason") == "mcp_host_dispatch_required"):
            return SubmitResult("BLOCKED", 1, data if isinstance(data, dict) else {}, "user_action")
        return SubmitResult("FAIL", 1, data if isinstance(data, dict) else {})

    def recovery_hint(self, result: SubmitResult) -> str | None:
        if result.blocked == "user_action":
            return "submit the prepared `mcp:newtake/create_node` envelope via the active Newtake MCP tool with the same idempotencyKey."
        return None

    def record_extra(self, version: str) -> dict:
        return {"newtake_mcp_schema": version}

    def default_runner(self, cmd: list) -> tuple:
        return (
            3,
            json.dumps({"status": "blocked", "reason": "mcp_host_dispatch_required"}),
            "submit via Newtake MCP create_node using prepared envelope",
        )
