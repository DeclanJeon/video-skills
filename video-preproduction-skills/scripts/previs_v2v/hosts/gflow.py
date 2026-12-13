"""gflow host adapter (DES-35 §5 PV3, §7; DES-60 §6). All Flow/gflow specifics live here.

External calls go through an injected runner; nothing here is imported by the neutral core.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Callable

from previs_v2v.motion_transfer import (  # noqa: F401  (re-exported for callers and golden tests)
    HostCapabilities, MotionTransferRequest, NoModelError, PreparedCall, Runner, SubmitResult, scrub as _scrub,
)

# Endpoint facts for this host (override per project in `model-facts/hosts/gflow.json`).
DEFAULT_ENDPOINT = {"max_reference_images": 5, "aspects": ["9:16", "16:9"], "min_gap_s": 600,
                    "prompt_single_line": True, "modes": ["video_edit", "i2v"]}


def resolve_model(models_json: dict, *, clip_s: float, ref_count: int = 0) -> str:
    """First non-retiring omni model that fits the clip and refs; returns a `--model` spelling."""
    for model in models_json.get("video", {}).get("models", []):
        if (model.get("retires_on") is None and str(model.get("name", "")).startswith("omni")
                and model.get("max_duration", 0) >= clip_s and model.get("ref_cap", 0) >= ref_count
                and clip_s >= min(model.get("durations") or [0])):
            aliases = model.get("aliases") or [model["name"]]
            return aliases[0]
    raise NoModelError(f"no non-retiring omni model fits clip_s={clip_s} refs={ref_count}")


def build_edit_command(plate: Path, prompt: str, *, model: str, aspect: str, out_file: Path,
                       max_credits: int | None, refs: list | tuple = (), resolution: str = "720p") -> list:
    if len(refs) > 5:
        raise ValueError("gflow video edit accepts at most 5 --ref images")
    cmd = ["gflow", "video", "edit", str(plate), prompt, "--model", model, "--resolution", resolution,
           "--aspect", aspect, "--out-file", str(out_file), "--json"]
    # a cap is the default; no cap only by explicit opt-in (max_credits=None), recorded by the caller
    cmd += ["--no-max-credits"] if max_credits is None else ["--max-credits", str(max_credits)]
    for ref in refs:
        cmd += ["--ref", str(ref)]
    return cmd


def build_i2v_command(initial_frame: Path, prompt: str, *, model: str, aspect: str, out_file: Path,
                      max_credits: int | None, end_frame: Path | None = None, duration_s: int | None = None,
                      resolution: str = "720p") -> list:
    """`previs_i2v` fallback (DES-39 §10): the storyboard panel is the initial frame. `gflow video i2v` takes frames
    OR references, never both, so no --ref is ever added here. An end frame limits the clip to 10 s."""
    if end_frame is not None and duration_s is not None and duration_s > 10:
        raise ValueError("i2v with an end frame is limited to 10 seconds")
    cmd = ["gflow", "video", "i2v", "--initial-frame", str(initial_frame), prompt, "--model", model, "--resolution", resolution,
           "--aspect", aspect, "--out-file", str(out_file), "--json"]
    if end_frame is not None:
        cmd += ["--end-frame", str(end_frame)]
    if duration_s is not None:
        cmd += ["--duration", str(int(duration_s))]
    cmd += ["--no-max-credits"] if max_credits is None else ["--max-credits", str(max_credits)]
    return cmd


def classify(result: dict, stderr: str = "") -> str:
    if result.get("status") == "ok" and result.get("succeeded") is not False:
        return "ok"
    text = (json.dumps(result, ensure_ascii=False) + " " + stderr).lower()
    if "credit-cap-exceeded" in text or "credit cap exceeded" in text:
        return "credit_cap"
    if "waf-rejection" in text or "unusual_activity" in text:
        return "waf"
    if "media-upload-rejected" in text or "consent" in text:
        return "consent"
    if "profile-locked" in text or "profile locked" in text:
        return "profile_locked"
    if "media-download" in text or "could not be downloaded" in text:
        return "media_download"        # Flow finished and billed the clip; only the download failed (recoverable, free)
    if "selector drift" in text:
        return "selector_drift"
    return "other"


def _parse(stdout: str) -> dict:
    try:
        data = json.loads(stdout)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


_BLOCK = {"waf": "cooldown", "consent": "user_action", "profile_locked": "lock", "credit_cap": "credit_cap",
          "media_download": "recover_download"}


def submit(cmd: list, *, runner: Runner, sleeper: Callable[[float], None], drift_wait_s: int = 120) -> SubmitResult:
    attempts = 0
    while True:
        attempts += 1
        _, stdout, stderr = runner(cmd)
        result = _scrub(_parse(stdout))
        kind = classify(result, stderr)
        if kind == "ok":
            return SubmitResult("ok", attempts, result)
        if kind in _BLOCK:
            return SubmitResult("BLOCKED", attempts, result, _BLOCK[kind])
        if kind == "selector_drift" and attempts == 1:
            sleeper(drift_wait_s)
            continue
        return SubmitResult("FAIL", attempts, result)


def spacing_wait(prev_submit_ts: float | None, now: float, gap_s: int = 600) -> float:
    if prev_submit_ts is None:
        return 0
    return max(0.0, prev_submit_ts + gap_s - now)


def default_runner(cmd: list) -> tuple:
    env = dict(os.environ)
    env.setdefault("GFLOW_CLI_LEASE_WAIT_SECONDS", "1500")
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return proc.returncode, proc.stdout, proc.stderr


# ----------------------------------------------------------------------------- adapter
def _load_endpoint(project: Path | None) -> tuple[dict, str]:
    if project is not None:
        path = Path(project) / "model-facts" / "hosts" / "gflow.json"
        if path.is_file():
            try:
                return {**DEFAULT_ENDPOINT, **json.loads(path.read_text(encoding="utf-8"))}, "project_endpoint"
            except ValueError:
                pass
    return dict(DEFAULT_ENDPOINT), "adapter_defaults"


class GflowAdapter:
    host = "gflow"

    def capabilities(self, project: Path | None = None) -> HostCapabilities:
        data, source = _load_endpoint(project)
        return HostCapabilities(host=self.host, modes=tuple(data["modes"]), max_reference_images=int(data["max_reference_images"]),
                                aspects=tuple(data["aspects"]), min_gap_s=int(data["min_gap_s"]),
                                prompt_single_line=bool(data["prompt_single_line"]), source=source)

    def preflight_items(self, which: Callable) -> list[dict]:
        return [{"item": "gflow", "status": "ok" if which("gflow") else "missing", "detail": ""},
                {"item": "flow_upload_consent", "status": "manual",
                 "detail": "user must accept 'no longer show' in the gflow profile Chrome; never auto-accepted (PV08)"}]

    def validate(self, req: MotionTransferRequest, project: Path | None = None) -> list[str]:
        caps = self.capabilities(project)
        problems = []
        label = "video edit" if req.mode == "video_edit" else "video i2v"
        if req.mode not in caps.modes:
            problems.append(f"gflow does not support mode {req.mode}")
        if req.aspect not in caps.aspects:
            problems.append(f"gflow {label} supports only {' or '.join(caps.aspects)} output, not {req.aspect}")
        if len(req.reference_images) > caps.max_reference_images:
            problems.append(f"gflow {label} accepts at most {caps.max_reference_images} --ref images")
        return problems

    def resolve_model(self, run: Runner, req: MotionTransferRequest) -> str:
        _, out, _ = run(["gflow", "models", "--json"])
        return resolve_model(json.loads(out), clip_s=req.duration_s, ref_count=len(req.reference_images))

    def credits(self, run: Runner) -> int | None:
        rc, out, _ = run(["gflow", "credits", "list", "--json"])
        try:
            return int(json.loads(out)["total_credits"])
        except (ValueError, KeyError, TypeError):
            return None

    def version(self, run: Runner) -> str:
        _, ver, _ = run(["gflow", "--version"])
        return ver.strip().split()[-1] if ver.strip() else "unknown"

    def prepare(self, req: MotionTransferRequest, *, model: str, max_credits: int | None, out_file: Path) -> PreparedCall:
        if req.mode == "video_edit":
            cmd = build_edit_command(req.motion_source, req.prompt, model=model, aspect=req.aspect, out_file=out_file,
                                     max_credits=max_credits, refs=req.reference_images, resolution=req.resolution)
            tool = "gflow video edit"
        else:
            cmd = build_i2v_command(req.first_frame, req.prompt, model=model, aspect=req.aspect, out_file=out_file,
                                    max_credits=max_credits, duration_s=int(round(req.duration_s)), resolution=req.resolution)
            tool = "gflow video i2v"
        arguments = {"model": model, "prompt": req.prompt, "references": [str(r) for r in (req.motion_source or req.first_frame, *req.reference_images) if r is not None],
                     "duration_s": req.duration_s, "aspect": req.aspect, "resolution": req.resolution,
                     "motion_source": str(req.motion_source) if req.motion_source else None,
                     "first_frame": str(req.first_frame) if req.first_frame else None}
        return PreparedCall(tool=tool, command=tuple(cmd), arguments=arguments)

    def submit(self, call: PreparedCall, *, runner: Runner, sleeper: Callable[[float], None]) -> SubmitResult:
        return submit(list(call.command), runner=runner, sleeper=sleeper)

    def recovery_hint(self, result: SubmitResult) -> str | None:
        if result.blocked == "recover_download":
            return ("the generation finished and was billed but the download failed. Recover the clip with "
                    "`gflow data list videos` (find the newest entry with local_path null) and `gflow download <media_id> --out <cut dir>` "
                    "(free). Do not resubmit: that would pay twice.")
        return None

    def record_extra(self, version: str) -> dict:
        return {"gflow_version": version}

    def default_runner(self, cmd: list) -> tuple:
        return default_runner(cmd)
