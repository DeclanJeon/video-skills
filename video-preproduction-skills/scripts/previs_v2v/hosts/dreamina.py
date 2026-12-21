"""Dreamina Canvas host adapter for previs_v2v motion transfer (DES-60 §6, DES-81).

Uses only verified `dreamina-canvas node create video` CLI flags. External calls go through
an injected runner; credit caps pass `--credit-ceiling` explicitly and paid runs never bypass
core approval gates.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Callable

from previs_v2v.motion_transfer import (
    HostCapabilities, MotionTransferRequest, NoModelError, PreparedCall, Runner, SubmitResult, scrub as _scrub,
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
        path = Path(project) / "model-facts" / "hosts" / "dreamina.json"
        if path.is_file():
            try:
                return {**DEFAULT_ENDPOINT, **json.loads(path.read_text(encoding="utf-8"))}, "project_endpoint"
            except ValueError:
                pass
    return dict(DEFAULT_ENDPOINT), "adapter_defaults"


def _unwrap_envelope(data: dict) -> dict:
    """Support both dreamina-canvas v2 envelope (`{schemaVersion:2, ok:true, data:{...}}`) and legacy flat dicts."""
    inner = data.get("data")
    return inner if isinstance(inner, dict) else data


def _parse_json(stdout: str) -> dict:
    try:
        data = json.loads(stdout)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def _format_ref(path_or_ref: Path | str) -> str:
    raw = str(path_or_ref)
    if raw.startswith(("node:", "res:", "uri:", "vid:")):
        return raw
    return f"uri:{raw}"


def build_video_command(
    req: MotionTransferRequest,
    *,
    model: str,
    out_file: Path,
    max_credits: int | None = None,
    project_id: str | None = None,
    dry_run: bool = False,
) -> list[str]:
    """Build a verified `dreamina-canvas node create video` command."""
    d_mode = "m2v" if req.mode == "video_edit" else "first_last_frame"
    dur_s = max(4, int(round(float(req.duration_s))))
    res = str(req.resolution or "720P").upper()
    if not res.endswith("P") and res.isdigit():
        res = f"{res}P"
    cmd: list[str] = [
        "dreamina-canvas", "node", "create", "video",
        "--mode", d_mode,
        "--model", model,
        "--ratio", req.aspect,
        "--duration", str(dur_s),
        "--resolution", res,
        "--title", out_file.stem,
        "--prompt", req.prompt,
        "--non-interactive",
        "--format", "json",
    ]
    if project_id:
        cmd.extend(["--project-id", project_id])
    refs: list[str] = []
    if req.mode == "video_edit" and req.motion_source is not None:
        refs.append(_format_ref(req.motion_source))
    elif req.mode == "i2v" and req.first_frame is not None:
        refs.append(_format_ref(req.first_frame))
    for r in req.reference_images:
        refs.append(_format_ref(r))
    for ref in refs:
        cmd.extend(["--ref", ref])
    if max_credits is not None:
        cmd.extend(["--credit-ceiling", str(int(max_credits))])
    if dry_run:
        cmd.append("--dry-run")
    return cmd


def classify(result: dict, stderr: str = "", returncode: int = 0) -> str:
    err_code = str(result.get("errorCode") or "").strip()
    if result.get("ok") is False or err_code:
        text = (json.dumps(result, ensure_ascii=False) + " " + stderr).lower()
        if any(k in text for k in ("credit-ceiling", "credit ceiling", "insufficient credit", "credit_cap", "credit_exceeded", "credit")):
            return "credit_cap"
        if any(k in text for k in ("auth", "login", "unauthorized", "sign in")):
            return "auth"
        if any(k in text for k in ("rate limit", "too many requests", "429")):
            return "cooldown"
        return "other"
    if returncode == 0 and result.get("status") in ("ok", "succeeded", "completed", None) and not result.get("error"):
        return "ok"
    text = (json.dumps(result, ensure_ascii=False) + " " + stderr).lower()
    if any(k in text for k in ("credit-ceiling", "credit ceiling", "insufficient credit", "credit_cap")):
        return "credit_cap"
    if any(k in text for k in ("auth", "login", "unauthorized", "sign in")):
        return "auth"
    if any(k in text for k in ("rate limit", "too many requests", "429")):
        return "cooldown"
    return "other"


class DreaminaAdapter:
    host = "dreamina"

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
            "item": "dreamina-canvas",
            "status": "ok" if which("dreamina-canvas") else "missing",
            "detail": "Dreamina Canvas CLI (video + model3d)",
        }]

    def validate(self, req: MotionTransferRequest, project: Path | None = None) -> list[str]:
        caps = self.capabilities(project)
        problems: list[str] = []
        if req.mode not in caps.modes:
            problems.append(f"dreamina does not support mode {req.mode}")
        if req.aspect not in caps.aspects:
            problems.append(f"dreamina supports aspects {', '.join(caps.aspects)}, not {req.aspect}")
        if len(req.reference_images) > caps.max_reference_images:
            problems.append(f"dreamina accepts at most {caps.max_reference_images} reference images")
        if req.mode == "video_edit" and req.motion_source is None:
            problems.append("dreamina video_edit requires motion_source")
        if req.mode == "i2v" and req.first_frame is None:
            problems.append("dreamina i2v requires first_frame")
        return problems

    def resolve_model(self, run: Runner, req: MotionTransferRequest) -> str:
        rc, out, _ = run(["dreamina-canvas", "model", "ls", "--type", "video", "--format", "json"])
        if rc != 0:
            raise NoModelError("dreamina-canvas model ls failed")
        raw = _parse_json(out)
        data = _unwrap_envelope(raw)
        models = data.get("models") or data.get("items") or raw.get("models") or raw.get("items") or []
        want_mode = "m2v" if req.mode == "video_edit" else "first_last_frame"
        for m in models:
            if not isinstance(m, dict):
                continue
            modes = m.get("modes") or []
            if not modes or want_mode in modes:
                mid = m.get("id") or m.get("model") or m.get("name")
                if mid:
                    return str(mid)
        raise NoModelError(f"no dreamina video model supports mode={want_mode}")

    def credits(self, run: Runner) -> int | None:
        for cmd in (["dreamina-canvas", "auth", "account", "--format", "json"], ["dreamina-canvas", "briefing", "--format", "json"]):
            rc, out, _ = run(cmd)
            if rc != 0:
                continue
            raw = _parse_json(out)
            data = _unwrap_envelope(raw)
            for src in (data, raw):
                for key in ("credits", "remaining_credits", "balance", "availableCredits"):
                    val = src.get(key)
                    if isinstance(val, (int, float)):
                        return int(val)
        return None

    def version(self, run: Runner) -> str:
        rc, out, _ = run(["dreamina-canvas", "version"])
        return out.strip().splitlines()[0] if rc == 0 and out.strip() else "unknown"

    def prepare(self, req: MotionTransferRequest, *, model: str, max_credits: int | None, out_file: Path) -> PreparedCall:
        cmd = build_video_command(req, model=model, out_file=out_file, max_credits=max_credits)
        refs = [str(r) for r in (req.motion_source if req.mode == "video_edit" else req.first_frame, *req.reference_images) if r is not None]
        arguments = {
            "mode": "m2v" if req.mode == "video_edit" else "first_last_frame",
            "model": model,
            "prompt": req.prompt,
            "duration_s": max(4, int(round(float(req.duration_s)))),
            "aspect": req.aspect,
            "resolution": str(req.resolution or "720P").upper(),
            "references": refs,
            "credit_ceiling": max_credits,
            "out_file": str(out_file),
        }
        return PreparedCall(tool="dreamina-canvas node create video", command=tuple(cmd), arguments=arguments)

    def submit(self, call: PreparedCall, *, runner: Runner, sleeper: Callable[[float], None]) -> SubmitResult:
        cmd = list(call.command)
        if "--dry-run" not in cmd:
            # Upload local existing --ref uri:<path> files to resource IDs when the runner supports it
            i = 0
            while i < len(cmd) - 1:
                if cmd[i] == "--ref" and cmd[i + 1].startswith("uri:"):
                    local_p = Path(cmd[i + 1][4:])
                    if local_p.is_file():
                        up_rc, up_out, up_err = runner(["dreamina-canvas", "resource", "upload", str(local_p), "--format", "json"])
                        res_id = None
                        if up_rc == 0 and up_out:
                            up_data = _unwrap_envelope(_parse_json(up_out))
                            res_id = up_data.get("resourceId") or up_data.get("id")
                        if up_rc != 0 or not res_id:
                            return SubmitResult("FAIL", 1, {"error": "resource_upload_failed", "file": str(local_p), "detail": (up_err or up_out)[-200:]})
                        cmd[i + 1] = f"res:{res_id}"
                i += 1
        if "--dry-run" not in cmd and "--run" not in cmd:
            cmd.extend(["--run", "--wait"])
        rc, stdout, stderr = runner(cmd)
        raw_result = _scrub(_parse_json(stdout))
        unwrapped = _unwrap_envelope(raw_result)
        kind = classify(raw_result, stderr, returncode=rc)
        if kind == "ok":
            out_file_str = str(call.arguments.get("out_file") or "").strip()
            out_path = Path(out_file_str) if out_file_str else None
            if out_path and not out_path.exists():
                dl_id = unwrapped.get("outputResourceId") or unwrapped.get("resourceId") or raw_result.get("resourceId")
                if dl_id:
                    dl_rc, _, dl_err = runner(["dreamina-canvas", "resource", "download", str(dl_id), "--output", str(out_path)])
                    if dl_rc != 0 or not out_path.is_file():
                        return SubmitResult("FAIL", 1, {**raw_result, "error": "resource_download_failed", "detail": (dl_err or "")[-200:]})
            return SubmitResult("ok", 1, raw_result)
        block_map = {"credit_cap": "credit_cap", "auth": "user_action", "cooldown": "cooldown"}
        if kind in block_map:
            return SubmitResult("BLOCKED", 1, raw_result, block_map[kind])
        return SubmitResult("FAIL", 1, raw_result)

    def recovery_hint(self, result: SubmitResult) -> str | None:
        if result.blocked == "user_action":
            return "run `dreamina-canvas auth login` in an interactive shell and retry without creating a duplicate node."
        return None

    def record_extra(self, version: str) -> dict:
        return {"dreamina_canvas_version": version}

    def default_runner(self, cmd: list) -> tuple:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return proc.returncode, proc.stdout, proc.stderr
