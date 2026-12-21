"""R-DUB-LOCALIZE execution chain (DES-43): validate -> align -> mix -> qa.

  validate  check a localization_plan against the DES-43 contract (rights + voice consent)
  align     compare dubbed wav durations with source unit slots; propose retime/split/trim —
            proposals only, never auto-applied beyond the approved alignment_plan
  mix       voiceover mix: dubbed units placed at their approved times over the original
            bed ducked to a fixed low level (lip-sync replacement is out of scope)
  qa        ebur128 loudness + true peak measurement with PASS/FAIL verdict

Every stage requires a valid localization_plan first — no rights, no consent, no execution.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "video-postproduction-skills"))

from postproduction.dubbing_localize import validate_localization_plan  # noqa: E402
import post_engine_bridge as _post_bridge  # noqa: E402,F401  (DES-85 canonical post bridge)

Record = dict[str, object]
ATEMPO_CAP = 1.3  # beyond this, retiming sounds wrong — split/trim must be proposed instead


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(path: Path) -> Record:
    return json.loads(path.read_text(encoding="utf-8"))


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=1200)


def ffprobe_duration(media: Path) -> float:
    done = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(media)])
    try:
        return float(json.loads(done.stdout)["format"]["duration"])
    except (ValueError, KeyError, json.JSONDecodeError) as error:
        raise RuntimeError(f"cannot measure duration of {media}: {error}") from error


def require_valid_plan(plan_path: Path) -> Record:
    if not plan_path.is_file():
        raise SystemExit(f"localization plan not found: {plan_path}")
    plan = _read_json(plan_path)
    errors = validate_localization_plan(plan)
    if errors:
        print("execution refused — localization plan invalid:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        raise SystemExit(2)
    return plan


# ---------- translation units ----------

def validate_translation_units(data: Record) -> list[str]:
    errors: list[str] = []
    if data.get("version") != 1:
        errors.append("translation_units.version must be 1")
    units = data.get("units")
    if not isinstance(units, list) or not units:
        errors.append("translation_units.units must be a non-empty list")
        return errors
    seen_ids: set[str] = set()
    previous_end = -1.0
    for index, unit in enumerate(units):
        if not isinstance(unit, dict):
            errors.append(f"unit[{index}] must be an object")
            continue
        uid = str(unit.get("unit_id") or f"unit[{index}]")
        for field in ("unit_id", "speaker_id", "source_start", "source_end", "target_text"):
            if field not in unit:
                errors.append(f"{uid}: {field} is required")
        if uid in seen_ids:
            errors.append(f"{uid}: duplicate unit_id")
        seen_ids.add(uid)
        try:
            start, end = float(unit["source_start"]), float(unit["source_end"])  # type: ignore[index]
            if end <= start:
                errors.append(f"{uid}: source_end must be after source_start")
            if start < previous_end - 0.001:
                errors.append(f"{uid}: units overlap or are out of order")
            previous_end = max(previous_end, end)
        except (KeyError, TypeError, ValueError):
            errors.append(f"{uid}: source_start/source_end must be numeric")
        if not str(unit.get("target_text") or "").strip():
            errors.append(f"{uid}: target_text must not be empty — translation itself is human/external")
    return errors


# ---------- align ----------

def align_units(units_path: Path, wav_dir: Path, out_path: Path) -> Record:
    data = _read_json(units_path)
    errors = validate_translation_units(data)
    if errors:
        print("align refused — translation units invalid:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        raise SystemExit(2)
    placements: list[Record] = []
    for unit in data["units"]:  # type: ignore[index]
        uid = str(unit["unit_id"])
        wav = wav_dir / f"{uid}.wav"
        slot = float(unit["source_end"]) - float(unit["source_start"])
        entry: Record = {"unit_id": uid, "speaker_id": unit["speaker_id"],
                         "slot_start": unit["source_start"], "slot_duration_s": round(slot, 3)}
        if not wav.is_file():
            entry["status"] = "missing_audio"
            entry["proposals"] = [{"action": "synthesize", "note": f"produce {wav.name} through an approved TTS backend first"}]
            placements.append(entry)
            continue
        measured = ffprobe_duration(wav)
        ratio = measured / slot if slot > 0 else 99.0
        entry.update({"status": "measured", "wav": wav.name, "measured_duration_s": round(measured, 3),
                      "ratio": round(ratio, 3)})
        proposals: list[Record] = []
        if ratio > 1.05:
            proposals.append({"action": "retime", "atempo": round(min(ratio, ATEMPO_CAP), 3),
                              "note": "proposal only — human picks retime/split/trim"})
            if ratio > ATEMPO_CAP:
                proposals.append({"action": "split_or_trim",
                                  "note": f"ratio {ratio:.2f} exceeds the atempo cap {ATEMPO_CAP}; retime alone would sound wrong"})
        elif ratio < 0.7:
            proposals.append({"action": "pad_or_extend", "note": "audio much shorter than the slot"})
        entry["proposals"] = proposals
        entry["placement"] = {"start_s": float(unit["source_start"]), "approved": False,
                              "note": "placement stays unapproved until a human accepts the alignment plan"}
        placements.append(entry)
    result = {"version": 1, "created_at": _now(), "source_units": str(units_path),
              "note": "alignment analysis — proposals are not applied automatically",
              "placements": placements}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


# ---------- mix ----------

def mix_voiceover(original: Path, wav_dir: Path, alignment_path: Path, out_path: Path, *,
                  bed_volume: float = 0.50, require_approved: bool = False) -> Record:
    alignment = _read_json(alignment_path)
    measured = [p for p in alignment["placements"] if p.get("status") == "measured"]  # type: ignore[index]
    units = [p for p in measured if (p.get("placement") or {}).get("approved") is True] if require_approved else measured
    if not units:
        if measured and require_approved:
            raise SystemExit("measured units exist but none have placement.approved=true")
        raise SystemExit("no measured units to mix — synthesize the dubbing audio first")
    inputs = ["-i", str(original)]
    # DES-88: speech-timed -6 dB bed ducking instead of crushing non-speech bed to 0.18
    duck_terms: list[str] = []
    for unit in units:
        s0 = max(0.0, float(unit["placement"]["start_s"]) - 0.12)
        dur_u = float(unit.get("measured_duration_s") or unit.get("slot_duration_s") or 1.0)
        s1 = s0 + max(0.2, dur_u) + 0.24
        duck_terms.append(f"between(t,{s0:.3f},{s1:.3f})")
    if duck_terms:
        expr = f"if({'+'.join(duck_terms)},{bed_volume:.3f},1.0)"
        filters = [f"[0:a]aresample=48000,aformat=channel_layouts=stereo,volume='{expr}':eval=frame[bed]"]
    else:
        filters = [f"[0:a]aresample=48000,aformat=channel_layouts=stereo,volume={bed_volume:.3f}[bed]"]
    mix_inputs = ["[bed]"]
    for index, unit in enumerate(units):
        wav = wav_dir / str(unit["wav"])
        if not wav.is_file():
            raise SystemExit(f"dub wav missing: {wav}")
        inputs += ["-i", str(wav)]
        delay_ms = int(float(unit["placement"]["start_s"]) * 1000)
        filters.append(f"[{index + 1}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms}[v{index}]")
        mix_inputs.append(f"[v{index}]")
    filters.append("".join(mix_inputs) + f"amix=inputs={len(mix_inputs)}:normalize=0,alimiter=limit=0.95[out]")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = _run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
                 "-map", "0:v", "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-shortest", str(out_path)])
    if done.returncode != 0 or not out_path.is_file():
        raise SystemExit(f"mix failed: {done.stderr[-400:]}")
    nsv = _post_bridge.check_non_silent(out_path)
    if not nsv.get("ok"):
        out_path.unlink(missing_ok=True)
        raise SystemExit(f"mix produced silent audio (DES-76): {nsv}")
    return {"ok": True, "output": str(out_path), "units_mixed": len(units),
            "bed_volume": bed_volume, "mixed_at": _now(), "non_silent_ok": True,
            "note": "voiceover-style ducking mix; lip-sync replacement is out of scope (DES-43)"}


# ---------- qa ----------

def measure_loudness(media: Path, *, target_lufs: float = -16.0, tolerance: float = 1.5) -> Record:
    done = _run(["ffmpeg", "-nostats", "-i", str(media), "-af", "ebur128=peak=true", "-f", "null", "-"])
    text = done.stderr + done.stdout
    if "Summary:" not in text:
        raise SystemExit(f"loudness measurement failed for {media}")
    summary = text.split("Summary:")[-1]
    lufs_match = re.search(r"\bI:\s+(-?[0-9.]+|-inf) LUFS", summary)
    peak_match = re.search(r"Peak:\s+(-?[0-9.]+|-inf) dBFS", summary)
    lra_match = re.search(r"\bLRA:\s+(-?[0-9.]+) LU", summary)
    lufs = float(lufs_match.group(1)) if lufs_match else -70.0
    peak = float(peak_match.group(1)) if peak_match else 0.0
    problems: list[str] = []
    if abs(lufs - target_lufs) > tolerance:
        problems.append(f"integrated loudness {lufs:+.1f} LUFS outside {target_lufs}±{tolerance}")
    if peak > -1.0:
        problems.append(f"true peak {peak:+.1f} dBFS above -1.0 ceiling")
    return {"version": 1, "media": str(media), "measured_at": _now(),
            "integrated_lufs": lufs, "true_peak_dbfs": peak,
            "lra_lu": float(lra_match.group(1)) if lra_match else None,
            "target": {"lufs": target_lufs, "tolerance": tolerance, "peak_ceiling_dbfs": -1.0},
            "verdict": "PASS" if not problems else "FAIL", "problems": problems}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="R-DUB-LOCALIZE execution chain (DES-43)")
    sub = parser.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate")
    v.add_argument("plan", type=Path)

    a = sub.add_parser("align")
    a.add_argument("plan", type=Path)
    a.add_argument("units", type=Path)
    a.add_argument("--wav-dir", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)

    m = sub.add_parser("mix")
    m.add_argument("plan", type=Path)
    m.add_argument("original", type=Path)
    m.add_argument("alignment", type=Path)
    m.add_argument("--wav-dir", type=Path, required=True)
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--bed-volume", type=float, default=0.18)
    m.add_argument("--strict-approved", action="store_true", help="Require placement.approved=true on measured units")

    q = sub.add_parser("qa")
    q.add_argument("plan", type=Path)
    q.add_argument("media", type=Path)
    q.add_argument("--target-lufs", type=float, default=-16.0)

    args = parser.parse_args(argv)
    if args.command == "validate":
        plan = _read_json(args.plan)
        errors = validate_localization_plan(plan)
        result: Record = {"ok": not errors, "errors": errors}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if not errors else 2

    require_valid_plan(args.plan)  # every executing stage is gated
    if args.command == "align":
        result = align_units(args.units, args.wav_dir, args.out)
    elif args.command == "mix":
        result = mix_voiceover(
            args.original, args.wav_dir, args.alignment, args.out,
            bed_volume=args.bed_volume, require_approved=args.strict_approved,
        )
    else:
        result = measure_loudness(args.media, target_lufs=args.target_lufs)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
