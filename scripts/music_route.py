#!/usr/bin/env python3
"""gemflow music routing (DES-38): prepare the call, classify the result, record the evidence.

gemflow is the only music provider. It tries the Gemini subscription routes itself and reports
`needs_approval` before any paid API call; this module never calls gemflow, never approves, and
never resubmits. The agent makes the single `mcp__gemflow__gemflow_music` call from the packet.

  set-duration  write the picture-lock length into an MPR (post fills it; preproduction leaves it null)
  plan-hash   hash of the MPR briefs (what AP-MUS approval is bound to)
  approve     record the user's approval of the music plan as a ledger RUL (gate AP-MUS)
  prepare     lint the brief, require the approval, write music/MUS-nn.call.json
  classify    map a gemflow result to wait / ask_user / audition / blocked_return_mpr / stop
  record      copy generated files into the project, measure sha256, write music/MUS-nn.result.json

Post-production only: music is `post_only` and its length comes from the picture lock.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "video-preproduction-skills" / "scripts"))

from cp2.ledger import Ledger  # noqa: E402
from music_prompt import lint_mpr  # noqa: E402

GATE = "AP-MUS"
TOOL = "mcp__gemflow__gemflow_music"
ACE_CREATE_TOOL = "mcp__ace-music__create_song"
ACE_CONTINUE_TOOL = "mcp__ace-music__continue_score"
ACTIONS = ("audition", "wait", "ask_user", "blocked_return_mpr", "stop")
EXIT_MEANING = {3: "gemflow login expired", 10: "gemflow route blocked by the provider (WAF/unusual activity)",
                20: "approval needed", 21: "all subscription routes exhausted and no paid route available",
                23: "no result came back (the provider answered without audio, or its screen changed)",
                30: "provider refused the content", 40: "transient provider error"}
RETRYABLE = (23, 40)        # gemflow_retry reruns the same job from the subscription routes; the user decides
DETAIL_LIMIT = 300
TEXT_LIMIT = 500           # provider_text: what the model says it made, kept next to the file


def _run(cmd: list[str]) -> str:
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return done.stdout + done.stderr


def measure_audio(path: Path) -> dict:
    """Objective facts about a generated file (length, loudness, peak, leading/trailing silence).

    This is evidence for post, not a listening result: it cannot say whether the music is any good.
    """
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        return {"measured": False, "reason": "ffmpeg/ffprobe not installed"}
    try:
        probe = json.loads(_run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=sample_rate,channels",
                                 "-of", "json", str(path)]))
        stream = probe["streams"][0]
        duration = float(probe["format"]["duration"])
        loudness = _run(["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"])
        summary = loudness.split("Summary:")[1]
        lufs = float(re.search(r"\bI:\s+(-?[0-9.]+|-inf) LUFS", summary).group(1).replace("-inf", "-70"))
        peak = float(re.search(r"Peak:\s+(-?[0-9.]+|-inf) dBFS", summary).group(1).replace("-inf", "-120"))
        quiet = _run(["ffmpeg", "-nostats", "-i", str(path), "-af", "silencedetect=n=-50dB:d=0.3", "-f", "null", "-"])
        starts = [float(m) for m in re.findall(r"silence_start: (-?[0-9.]+)", quiet)]
        ends = [float(m) for m in re.findall(r"silence_end: ([0-9.]+)", quiet)]
        leading = ends[0] if starts and starts[0] <= 0.05 and ends else 0.0
        trailing = round(duration - starts[-1], 2) if starts and (len(ends) < len(starts) or abs(ends[-1] - duration) < 0.1) else 0.0
        return {"measured": True, "duration_s": round(duration, 2), "sample_rate": int(stream["sample_rate"]),
                "channels": int(stream["channels"]), "integrated_lufs": lufs, "true_peak_dbfs": peak,
                "leading_silence_s": round(leading, 2), "trailing_silence_s": max(trailing, 0.0)}
    except (OSError, ValueError, KeyError, IndexError, AttributeError, subprocess.SubprocessError) as error:
        return {"measured": False, "reason": f"could not measure: {error!r}"[:200]}


def _warnings(measure: dict, target: float | None) -> list[str]:
    if not measure.get("measured"):
        return [f"not measured: {measure.get('reason')}"]
    out = []
    if measure["true_peak_dbfs"] > 0:
        out.append(f"true peak {measure['true_peak_dbfs']:+.1f} dBFS is above 0: lower the gain before mixing")
    if target and abs(measure["duration_s"] - target) > 1.0:
        out.append(f"duration {measure['duration_s']}s differs from the {target}s target: trim/loop per edit_plan "
                   "(gemflow cannot set the length)")
    if measure["trailing_silence_s"] > 0.5:
        out.append(f"{measure['trailing_silence_s']}s of trailing silence: trim it")
    return out


def _provider_text(result: dict) -> str | None:
    text = result.get("text")
    return str(text)[:TEXT_LIMIT] if text else None


def _detail(result: dict) -> str:
    return str(result.get("detail") or "")[:DETAIL_LIMIT]


class RouteError(ValueError):
    """The call cannot be prepared or recorded; the message names what is missing."""


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _briefs(project: Path) -> list[Path]:
    found = sorted((project / "06_prompt").glob("MPR-*.map.json"))
    if not found:
        raise RouteError("no MPR briefs under 06_prompt/")
    return found


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RouteError(f"{path.name}: {error}") from error
    if not isinstance(data, dict):
        raise RouteError(f"{path.name} is not a JSON object")
    return data


def plan_sha256(project: Path) -> str:
    root = project.resolve(strict=True)
    items = [[p.relative_to(root).as_posix(), _sha(p)] for p in _briefs(root)]
    return hashlib.sha256(json.dumps(items).encode()).hexdigest()


def set_duration(
    mpr_path: Path,
    seconds: float,
    picture_lock_ref: str,
    *,
    source_prefix: str = "post:picture_lock",
) -> None:
    """Write authoritative target length into an MPR (board/animatic/production/picture-lock)."""
    if isinstance(seconds, bool) or seconds <= 0:
        raise RouteError("duration must be positive")
    data = _read(mpr_path)
    data["target_duration_s"] = {"value": seconds, "source": f"{source_prefix}:{picture_lock_ref}"}
    mpr_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def approve_plan(project: Path, statement: str) -> dict:
    root = project.resolve(strict=True)
    if not statement.strip():
        raise RouteError("the user's approval statement (verbatim) is required")
    digest = plan_sha256(root)
    book = Ledger.load(root)
    taken = [int(m.group(1)) for key in book.artifacts if (m := re.fullmatch(r"RUL-(\d{2})", key))]
    rul_id = f"RUL-{(max(taken) + 1) if taken else 1:02d}"
    path = root / "00_brief" / f"{rul_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"# {rul_id} — music approval ({GATE})\n\ngate: {GATE}\nplan_sha256: {digest}\n"
        f"approved_statement: {statement.strip()}\n"
        f"approved_at: {datetime.now(timezone.utc).isoformat(timespec='seconds')}\napproved_by: user\n", encoding="utf-8")
    book.register(rul_id, path.relative_to(root), 1, [])
    return {"ok": True, "rul": rul_id, "plan_sha256": digest}


def check_plan(project: Path) -> dict:
    root = project.resolve(strict=True)
    digest = plan_sha256(root)
    ledger = json.loads((root / "ledger.json").read_text(encoding="utf-8")) if (root / "ledger.json").is_file() else {}
    for key, versions in sorted((ledger.get("artifacts") or {}).items(), reverse=True):
        if not key.startswith("RUL-") or not versions or versions[-1].get("status") != "current":
            continue
        file = root / versions[-1]["path"]
        text = file.read_text(encoding="utf-8", errors="replace") if file.is_file() else ""
        if (re.search(rf"^gate:\s*{GATE}\s*$", text, re.M) and re.search(rf"^plan_sha256:\s*{digest}\s*$", text, re.M)
                and re.search(r"^approved_by:\s*\S", text, re.M) and re.search(r"^approved_statement:\s*\S", text, re.M)):
            return {"ok": True, "rul": key, "plan_sha256": digest}
    return {"ok": False, "reason": f"no current {GATE} approval bound to the music plan ({digest[:12]}); show the plan and ask the user"}


def prepare_call(project: Path, mpr_path: Path, *, provider: str = "auto") -> dict:
    root = project.resolve(strict=True)
    brief = _read(mpr_path)
    if brief.get("none_reason"):
        raise RouteError(f"music not needed for {brief.get('mus_id')}: {brief['none_reason']}")
    blocking = [f for f in lint_mpr(brief, post=True) if f["severity"] in ("error", "unverified")]
    if blocking:
        raise RouteError("; ".join(f'{f["code"]}: {f["message"]}' for f in blocking[:4]))
    mus = str(brief["mus_id"])
    record = Ledger.load(root).resolve(mus)
    if not record or record["status"] != "current":
        raise RouteError(f"{mus} is not a current music cue in this project's ledger")
    approval = check_plan(root)
    if not approval["ok"]:
        raise RouteError(f'{GATE}: {approval["reason"]}')
    provs = brief.get("providers") or {}
    if provider != "auto":
        chosen = provider
    elif isinstance(provs.get("ace_music"), dict):
        chosen = "ace_music"
    elif isinstance(provs.get("dreamina_music"), dict):
        chosen = "dreamina_music"
    else:
        chosen = "gemflow"

    if chosen == "ace_music":
        ace_cfg = provs.get("ace_music")
        if not isinstance(ace_cfg, dict) or not ace_cfg.get("prompt"):
            raise RouteError("providers.ace_music.prompt is missing")
        cont_id = ace_cfg.get("continue_from_song_id")
        tool = ACE_CONTINUE_TOOL if cont_id else ACE_CREATE_TOOL
        arguments: dict[str, object] = {
            "prompt": ace_cfg["prompt"],
            "instrumental": bool(ace_cfg.get("instrumental", brief.get("vocal") == "none")),
            "duration_s": brief["target_duration_s"]["value"],
        }
        lyrics = str(ace_cfg.get("lyrics") or "").strip()
        if lyrics and not arguments["instrumental"]:
            arguments["lyrics"] = lyrics
        if cont_id:
            arguments["song_id"] = str(cont_id)
        packet: dict[str, object] = {
            "format": "music-call/1",
            "provider": "ace_music",
            "mus_id": mus,
            "tool": tool,
            "arguments": arguments,
            "mpr_sha256": _sha(mpr_path),
            "plan_sha256": approval["plan_sha256"],
            "approval": approval["rul"],
            "target_duration_s": brief["target_duration_s"]["value"],
            "approval_note": "Call ace-music MCP once using tool/arguments; poll status before any retry.",
        }
    elif chosen == "dreamina_music":
        dm_cfg = provs.get("dreamina_music")
        if not isinstance(dm_cfg, dict) or not dm_cfg.get("prompt"):
            raise RouteError("providers.dreamina_music.prompt is missing")
        packet = {
            "format": "music-call/1",
            "provider": "dreamina_music",
            "mus_id": mus,
            "tool": "dreamina-canvas",
            "arguments": {"prompt": dm_cfg["prompt"], "duration_s": brief["target_duration_s"]["value"]},
            "mpr_sha256": _sha(mpr_path),
            "plan_sha256": approval["plan_sha256"],
            "approval": approval["rul"],
            "target_duration_s": brief["target_duration_s"]["value"],
            "approval_note": "Submit music node via dreamina-canvas once; poll before any retry.",
        }
    else:
        gemflow = provs["gemflow"]
        arguments = {"prompt": gemflow["prompt"], "clip": bool(gemflow.get("clip"))}
        if gemflow.get("via"):
            arguments["via"] = gemflow["via"]
        packet = {
            "format": "music-call/1", "mus_id": mus, "tool": TOOL, "arguments": arguments,
            "mpr_sha256": _sha(mpr_path), "plan_sha256": approval["plan_sha256"], "approval": approval["rul"],
            "target_duration_s": brief["target_duration_s"]["value"],
            "approval_note": "If gemflow returns needs_approval, show model and estimated cost to the user; "
                             "call gemflow_approve only after their explicit yes. Never resubmit a running job.",
        }
    out = root / "music" / f"{mus.split('@')[0]}.call.json"
    if out.is_file() and _read(out).get("mpr_sha256") == packet["mpr_sha256"]:
        return _read(out)   # the same brief is already prepared: a retry must not create a second job
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return packet


def classify(result: dict) -> dict:
    status = result.get("status")
    code = result.get("exit_code")
    if status in ("succeeded", "completed", "complete", "ready"):
        if result.get("files") or result.get("audio_path"):
            return {"action": "audition", "reason": "generated; listen to it before it becomes a cue"}
        return {"action": "stop", "reason": "provider reported success but returned no files"}
    if status in ("running", "queued", "processing", "generating"):
        return {"action": "wait", "job_id": result.get("job_id"),
                "reason": "still generating: poll job status with this job_id; never resubmit"}
    if status == "needs_approval":
        return {"action": "ask_user", "show_user": result.get("approval"),
                "reason": "subscription limit reached; a paid API call needs the user's explicit yes (model and cost shown)"}
    if status == "held":
        return {"action": "blocked_return_mpr", "detail": _detail(result),
                "reason": "all subscription routes are exhausted and no paid route is available; return the MPR and retry later"}
    meaning = EXIT_MEANING.get(code) if isinstance(code, int) else None
    decision = {"action": "stop", "detail": _detail(result), "job_id": result.get("job_id"),
                "reason": f"{status or 'no status'}: {meaning or 'unrecognised result'}; do not switch provider or resubmit"}
    if code in RETRYABLE:
        decision["retry_via"] = "mcp__gemflow__gemflow_retry"   # same job, no duplicate; ask the user first
    return decision


def record_result(project: Path, mus_id: str, result: dict, *, listened: bool) -> dict:
    root = project.resolve(strict=True)
    stem = mus_id.split("@")[0]
    call = root / "music" / f"{stem}.call.json"
    if not call.is_file():
        raise RouteError(f"no prepared call for {stem}; run prepare first")
    decision = classify(result)
    files: list[dict] = []
    warnings: list[str] = []
    target_s = (_read(call).get("target_duration_s"))
    ok = False
    if result.get("status") == "succeeded":
        for index, name in enumerate(result.get("files") or []):
            source = Path(name)
            if not source.is_file() or source.stat().st_size == 0:
                raise RouteError(f"generated file is missing or empty: {name}")
            job = str(result.get("job_id") or "job")[:8]
            target = root / "music" / f"{stem}.gemflow-{job}-{index + 1}{source.suffix}"
            shutil.copyfile(source, target)
            measured = measure_audio(target)
            entry = {"source": str(source), "project_path": target.relative_to(root).as_posix(),
                     "sha256": _sha(target), "bytes": target.stat().st_size, "measurement": measured}
            if measured.get("measured") and target_s:
                entry["duration_delta_s"] = round(measured["duration_s"] - target_s, 2)
            files.append(entry)
            warnings += [f"{target.name}: {w}" for w in _warnings(measured, target_s)]
        ok = bool(files)
    saved = {"format": "music-result/1", "mus_id": mus_id, "job_id": result.get("job_id"), "status": result.get("status"),
             "route": result.get("route"), "ok": ok, "files": files, "decision": decision,
             "target_duration_s": target_s, "warnings": warnings, "provider_text": _provider_text(result),
             "listened": bool(listened), "next": "listen before CueSheet" if ok and not listened else
             ("CueSheet" if ok else decision["reason"]), "call_mpr_sha256": _read(call)["mpr_sha256"]}
    (root / "music" / f"{stem}.result.json").write_text(json.dumps(saved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return saved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("plan-hash", "approve", "prepare", "record"):
        sub.add_parser(name).add_argument("--project", type=Path, required=True)
    sub.choices["approve"].add_argument("--statement", required=True, help="the user's approval, verbatim")
    sub.choices["prepare"].add_argument("--map", dest="mpr", type=Path, required=True)
    sub.choices["prepare"].add_argument("--provider", choices=("auto", "ace_music", "dreamina_music", "gemflow"), default="auto")
    sub.choices["record"].add_argument("--mus", required=True)
    sub.choices["record"].add_argument("--result", type=Path, required=True)
    sub.choices["record"].add_argument("--listened", action="store_true", help="only if a person actually listened")
    sub.add_parser("classify").add_argument("--result", type=Path, required=True)
    duration = sub.add_parser("set-duration")
    duration.add_argument("--map", dest="mpr", type=Path, required=True)
    duration.add_argument("--seconds", type=float, required=True)
    duration.add_argument("--ref", required=True, help="picture-lock reference, e.g. its cut id or hash")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "set-duration":
            set_duration(args.mpr, args.seconds, args.ref)
            out = {"ok": True, "map": args.mpr.name, "seconds": args.seconds}
        elif args.cmd == "plan-hash":
            out = {"plan_sha256": plan_sha256(args.project)}
        elif args.cmd == "approve":
            out = approve_plan(args.project, args.statement)
        elif args.cmd == "prepare":
            out = prepare_call(args.project, args.mpr, provider=args.provider)
        elif args.cmd == "classify":
            out = classify(_read(args.result))
        else:
            out = record_result(args.project, args.mus, _read(args.result), listened=args.listened)
    except (RouteError, OSError, ValueError, KeyError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
