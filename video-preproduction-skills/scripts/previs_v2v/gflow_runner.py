"""gflow V2V submission policy (DES-35 §5 PV3, §7). External calls go through an injected runner."""
from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

Runner = Callable[[list], tuple]  # cmd -> (returncode, stdout, stderr)
_SECRET_KEYS = ("cookie", "token", "secret", "password", "authorization")


class NoModelError(RuntimeError):
    pass


@dataclass
class SubmitResult:
    status: str  # ok | FAIL | BLOCKED
    attempts: int
    result: dict = field(default_factory=dict)
    blocked: str | None = None  # cooldown | user_action | lock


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


def _scrub(value):
    if isinstance(value, dict):
        return {k: ("[redacted]" if any(s in k.lower() for s in _SECRET_KEYS) else _scrub(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub(v) for v in value]
    return value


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
