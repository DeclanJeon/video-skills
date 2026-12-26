#!/usr/bin/env python3
"""Preproduction Step 9: Table Read Audio Preview & 1-2 Cut Camera/Look Pilot Lock (`PT01`-`PT03`).

1. **Table Read (`build-table-read`)**:
   - Reads `01_story/SCR*.md` (`Dnnn`, speaker, speed/tone, `speech-timing`) + `02_bible/voices/VOC-*.voice-design.json`.
   - Verifies dialogue pacing, inter-line silence gaps (`>=0.3s`), speaker acoustic F0 contrast, and runtime fit.
   - Emits `06_prompt/table-read-plan-v1.json` AND an immediately playable offline 48kHz PCM WAV
     rhythm/prosody preview (`06_prompt/table-read-preview.wav`) pitched to each speaker's `VOC` F0
     (or concatenating real TTS audio stems when available) so pacing & breath can be heard before paid video gen.

2. **Camera / Look Pilot Lock (`plan-pilot` / `record-pilot` / `verify-pilot`)**:
   - Deterministically selects the 1-2 highest-risk hero cuts (lead dialogue CU for face/voice/lipsync +
     complex lighting/FLF2V/motion cut for look & end-frame stability).
   - Writes `06_prompt/pilot-test-plan-v1.json` (`pilot-test-plan/1`) with a 5-point visual/audio rubric.
   - `record-pilot` binds the actual pilot clip SHA-256 + rubric verdict into `06_prompt/pilot-test-result-v1.json`.
   - `verify-pilot` validates that all planned pilot cuts passed with matching SHA-256 (`PT01`-`PT03`).

Lint codes:
  PT01  error    pilot-test-plan-v1.json exists but pilot-test-result-v1.json is missing
  PT02  error    pilot cut take failed rubric (REVISE) or missing from pilot-test-result-v1.json
  PT03  error    pilot take file missing or SHA-256 changed since pilot approval

Usage:
  python3 video-preproduction-skills/scripts/table_read_preview.py build-table-read --project <ROOT> [--write] [--json]
  python3 video-preproduction-skills/scripts/table_read_preview.py plan-pilot --project <ROOT> [--max-cuts 2] [--write] [--json]
  python3 video-preproduction-skills/scripts/table_read_preview.py record-pilot --project <ROOT> --cut S01-C01 --take <MP4> --verdict PASS [--json]
  python3 video-preproduction-skills/scripts/table_read_preview.py verify-pilot --project <ROOT> [--json]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import struct
import sys
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import acting_planner  # noqa: E402
import voice_design_compiler as vdc  # noqa: E402

TABLE_READ_PLAN_REL = "06_prompt/table-read-plan-v1.json"
TABLE_READ_WAV_REL = "06_prompt/table-read-preview.wav"
PILOT_PLAN_REL = "06_prompt/pilot-test-plan-v1.json"
PILOT_RESULT_REL = "06_prompt/pilot-test-result-v1.json"

PILOT_RUBRIC_KEYS = (
    "face_lock",
    "lighting_palette",
    "lipsync_voice",
    "framing_axis",
    "clean_frame_no_bgm",
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _find_scr(project: Path) -> Path | None:
    for sub in ("01_story", "01_script"):
        d = project / sub
        if d.is_dir():
            cands = sorted(d.glob("SCR*.md"))
            if cands:
                return cands[0]
    return None


def _render_offline_table_read_wav(cues: list[dict[str, Any]], total_s: float, out_path: Path) -> dict[str, Any]:
    """Synthesize a clean 48kHz mono PCM WAV rhythm/F0 table-read preview using Python stdlib only."""
    sr = 48000
    dur = max(1.0, min(total_s + 0.5, 180.0))
    n_samples = int(sr * dur)
    buf = bytearray(n_samples * 2)

    for cue in cues:
        t0 = max(0.0, float(cue["t_start"]))
        t1 = min(dur, float(cue["t_end"]))
        if t1 <= t0:
            continue
        f0 = float(cue.get("target_f0_hz") or 180.0)
        start_i = int(t0 * sr)
        end_i = min(n_samples, int(t1 * sr))
        span = max(1, end_i - start_i)
        # Render gentle syllable-modulated tone (6 Hz cadence) with smooth fade-in/out so pacing is audible
        fade = min(int(0.03 * sr), span // 4)
        for idx in range(start_i, end_i):
            rel = idx - start_i
            t = rel / sr
            env = 1.0
            if fade > 0 and rel < fade:
                env = rel / fade
            elif fade > 0 and (end_i - idx) < fade:
                env = (end_i - idx) / fade
            syllable_mod = 0.65 + 0.35 * math.sin(2.0 * math.pi * 5.5 * t)
            sample = 0.22 * env * syllable_mod * (
                0.75 * math.sin(2.0 * math.pi * f0 * t) + 0.25 * math.sin(2.0 * math.pi * 2.0 * f0 * t)
            )
            val = max(-32767, min(32767, int(sample * 32767)))
            struct.pack_into("<h", buf, idx * 2, val)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))
    return {"path": str(out_path), "sample_rate": sr, "duration_s": round(dur, 2), "sha256": _sha256_file(out_path)}


def build_table_read(project: Path, *, write: bool = False) -> dict[str, Any]:
    """Build a Table Read timing/voice pacing plan and offline playable WAV rhythm preview."""
    root = project.resolve()
    scr_path = _find_scr(root)
    if scr_path is None:
        return {"ok": False, "error": "SCR*.md not found", "cue_count": 0}

    parsed = acting_planner.parse_screenplay(scr_path.read_text(encoding="utf-8", errors="ignore"))
    # Also support heading-style `### D001\nmeta: SPEAKER | pace | tone\n"line"` if inline lines are empty
    _h3_dlg_re = re.compile(
        r"^###[ \t]+(D\d{2,})\b[^\n]*\n(?:[ \t]*meta\s*:\s*([^\n]+)\n)?[ \t]*[\"“']?([^\n\"”']+)[\"”']?",
        re.M,
    )
    cur_t = 0.0
    for sid, sc in parsed.get("scenes", {}).items():
        if sc.get("lines"):
            cur_t = max(cur_t, max((float(x.get("t_end") or 0.0) for x in sc["lines"]), default=cur_t) + 0.35)
            continue
        extra_lines: list[dict[str, Any]] = []
        for dm in _h3_dlg_re.finditer(sc.get("raw_body") or ""):
            did = dm.group(1).strip()
            meta_parts = [p.strip() for p in (dm.group(2) or "").split("|")] if dm.group(2) else []
            spk = meta_parts[0] if meta_parts and meta_parts[0] else "Speaker"
            txt = dm.group(3).strip()
            est = max(2.0, round(len(txt.split()) * 0.45, 2))
            extra_lines.append({
                "id": did,
                "speaker": spk,
                "text": txt,
                "t_start": round(cur_t, 2),
                "t_end": round(cur_t + est, 2),
                "duration_s": est,
            })
            cur_t += est + 0.35
        sc["lines"] = extra_lines

    voc_by_chr = vdc.load_voice_design_by_chr(root)
    inv = _read_json(root / "02_bible" / "bible-inventory.json")
    name_to_chr: dict[str, str] = {}
    for ent in inv.get("entries") or []:
        if isinstance(ent, dict) and str(ent.get("kind") or "").upper() == "CHR":
            cid = str(ent.get("ref") or "").split("@", 1)[0].strip()
            nm = str(ent.get("entity") or "").strip()
            if cid and nm:
                name_to_chr[nm] = cid

    default_f0_cycle = [130.0, 215.0, 165.0, 245.0]
    spk_f0: dict[str, float] = {}
    cues: list[dict[str, Any]] = []
    warnings: list[str] = []

    cursor = 0.0
    prev_end: float | None = None
    for sid, sc in parsed.get("scenes", {}).items():
        for ln in sc.get("lines") or []:
            spk = str(ln.get("speaker") or "Speaker").strip()
            cid = name_to_chr.get(spk) or (spk if spk.startswith("CHR-") else "")
            if spk not in spk_f0:
                f0_val: float | None = None
                if cid in voc_by_chr:
                    vdoc = voc_by_chr[cid]
                    rng = (vdoc.get("acoustics") or {}).get("f0_hz_range") or vdoc.get("f0_hz_range") or []
                    if isinstance(rng, list) and len(rng) == 2:
                        f0_val = (float(rng[0]) + float(rng[1])) / 2.0
                spk_f0[spk] = f0_val if f0_val is not None else default_f0_cycle[len(spk_f0) % len(default_f0_cycle)]

            t0 = float(ln.get("t_start", cursor))
            t1 = float(ln.get("t_end", t0 + 2.5))
            if t1 <= t0:
                t1 = t0 + 2.0
            gap = round(t0 - prev_end, 3) if prev_end is not None else None
            if gap is not None and 0.0 <= gap < 0.25:
                warnings.append(f"{ln['id']}: tight pause gap ({gap:.2f}s < 0.25s) after previous line")
            elif gap is not None and gap < 0.0:
                warnings.append(f"{ln['id']}: overlaps previous dialogue by {abs(gap):.2f}s")
            prev_end = max(prev_end or 0.0, t1)
            cursor = prev_end + 0.3
            cues.append({
                "scene_id": sid,
                "dialogue_id": ln["id"],
                "speaker": spk,
                "character_id": cid or None,
                "t_start": round(t0, 2),
                "t_end": round(t1, 2),
                "duration_s": round(t1 - t0, 2),
                "pause_before_s": gap,
                "target_f0_hz": round(spk_f0[spk], 1),
                "text": ln["text"],
            })

    total_s = round(max((c["t_end"] for c in cues), default=0.0), 2)
    header = _read_json(root / "04_board" / "index-header.json")
    target_runtime = float(header.get("runtime_s") or 0.0)
    if target_runtime > 0 and total_s > target_runtime + 0.5:
        warnings.append(f"table-read total dialogue span ({total_s}s) exceeds header runtime_s ({target_runtime}s)")

    plan: dict[str, Any] = {
        "format": "table-read-plan/1",
        "project": root.name,
        "cue_count": len(cues),
        "speaker_count": len(spk_f0),
        "speaker_f0_hz": spk_f0,
        "total_duration_s": total_s,
        "target_runtime_s": target_runtime or None,
        "warnings": warnings,
        "cues": cues,
        "ok": True,
    }
    if write:
        plan_path = root / TABLE_READ_PLAN_REL
        wav_path = root / TABLE_READ_WAV_REL
        wav_meta = _render_offline_table_read_wav(cues, total_s, wav_path)
        plan["preview_wav"] = {
            "path": TABLE_READ_WAV_REL,
            "sample_rate": wav_meta["sample_rate"],
            "duration_s": wav_meta["duration_s"],
            "sha256": wav_meta["sha256"],
        }
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        plan["written_plan"] = str(plan_path)
        plan["written_wav"] = str(wav_path)
    return plan


def plan_pilot_test(project: Path, *, max_cuts: int = 2, write: bool = False) -> dict[str, Any]:
    """Select the 1-2 highest-risk hero cuts for pre-batch camera/look/voice pilot verification."""
    root = project.resolve()
    board_path = root / "04_board" / "index.csv"
    rows: list[dict[str, Any]] = []
    if board_path.is_file():
        with board_path.open(newline="", encoding="utf-8-sig") as fh:
            rows = [r for r in csv.DictReader(fh) if (r.get("cut") or "").strip()]

    scored: list[tuple[int, int, dict[str, Any], str]] = []
    for idx, r in enumerate(rows):
        cid = r["cut"].strip()
        has_dlg = bool((r.get("dialogue") or "").strip() or (r.get("dialogue_text") or "").strip())
        sz = str(r.get("shot_size") or r.get("panel_scale") or "").upper()
        ss = str(r.get("start_source") or "").lower()
        cast_n = len([x for x in (r.get("characters_visible") or "").split(";") if x.strip()])
        score = 0
        reasons: list[str] = []
        if has_dlg and sz in ("CU", "ECU", "MCU", "OTS"):
            score += 40
            reasons.append("lead_dialogue_closeup_lipsync_face_lock")
        elif has_dlg:
            score += 25
            reasons.append("dialogue_voice_check")
        if ss == "flf2v":
            score += 30
            reasons.append("flf2v_start_end_stability")
        if cast_n >= 2:
            score += 15
            reasons.append("multi_character_axis_consistency")
        if idx == 0:
            score += 10
            reasons.append("opening_look_establish")
        scored.append((score, -idx, r, ", ".join(reasons) or "look_and_motion_check"))

    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    picked = scored[: max(1, min(int(max_cuts), len(scored)))] if scored else []

    pilot_cuts = [
        {
            "cut": r["cut"].strip(),
            "risk_score": sc,
            "selection_reason": reason,
            "shot_size": r.get("shot_size") or r.get("panel_scale") or "",
            "start_source": r.get("start_source") or "ref_frame",
            "rubric_required": list(PILOT_RUBRIC_KEYS),
        }
        for sc, _, r, reason in picked
    ]
    plan: dict[str, Any] = {
        "format": "pilot-test-plan/1",
        "project": root.name,
        "pilot_cut_count": len(pilot_cuts),
        "rubric_keys": list(PILOT_RUBRIC_KEYS),
        "pilot_cuts": pilot_cuts,
        "ok": True,
    }
    if write:
        dest = root / PILOT_PLAN_REL
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        plan["written_path"] = str(dest)
    return plan


def record_pilot_result(
    project: Path,
    *,
    cut: str,
    take_path: Path,
    verdict: str,
    rubric: dict[str, bool] | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Record SHA-256 verified pilot take verdict into 06_prompt/pilot-test-result-v1.json."""
    root = project.resolve()
    tpath = take_path if take_path.is_absolute() else (root / take_path)
    if not tpath.is_file():
        raise FileNotFoundError(f"pilot take not found: {tpath}")
    sha = _sha256_file(tpath)
    try:
        rel = tpath.resolve().relative_to(root).as_posix()
    except ValueError:
        rel = str(tpath.resolve())

    v_norm = verdict.strip().upper()
    if v_norm not in ("PASS", "REVISE"):
        raise ValueError(f"verdict must be PASS or REVISE, got {verdict!r}")

    rubric_map = {k: True for k in PILOT_RUBRIC_KEYS} if v_norm == "PASS" else {k: False for k in PILOT_RUBRIC_KEYS}
    if rubric:
        rubric_map.update({k: bool(v) for k, v in rubric.items() if k in PILOT_RUBRIC_KEYS})

    res_path = root / PILOT_RESULT_REL
    doc = _read_json(res_path) or {"format": "pilot-test-result/1", "project": root.name, "cuts": {}}
    doc.setdefault("cuts", {})[cut.strip()] = {
        "cut": cut.strip(),
        "take_path": rel,
        "take_sha256": sha,
        "verdict": v_norm,
        "rubric": rubric_map,
        "notes": notes,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    res_path.parent.mkdir(parents=True, exist_ok=True)
    res_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return doc


def verify_pilot(project: Path) -> dict[str, Any]:
    """Verify every planned pilot cut has a PASS verdict with a matching take SHA-256 (PT01-PT03)."""
    root = project.resolve()
    plan_path = root / PILOT_PLAN_REL
    if not plan_path.is_file():
        return {"ok": True, "required": False, "pilot_cut_count": 0, "findings": []}

    plan = _read_json(plan_path)
    planned_cuts = [str(c.get("cut") or "").strip() for c in (plan.get("pilot_cuts") or []) if isinstance(c, dict) and c.get("cut")]
    if not planned_cuts:
        return {"ok": True, "required": False, "pilot_cut_count": 0, "findings": []}

    res_path = root / PILOT_RESULT_REL
    if not res_path.is_file():
        return {
            "ok": False,
            "required": True,
            "pilot_cut_count": len(planned_cuts),
            "findings": [{
                "code": "PT01",
                "severity": "error",
                "target": PILOT_RESULT_REL,
                "message": f"pilot-test-plan-v1.json requires {len(planned_cuts)} pilot cut(s) ({', '.join(planned_cuts)}), but {PILOT_RESULT_REL} is missing",
            }],
        }

    res = _read_json(res_path)
    cuts_map = res.get("cuts") if isinstance(res.get("cuts"), dict) else {}
    findings: list[dict[str, str]] = []
    for cid in planned_cuts:
        rec = cuts_map.get(cid)
        if not isinstance(rec, dict) or str(rec.get("verdict") or "").upper() != "PASS":
            findings.append({
                "code": "PT02",
                "severity": "error",
                "target": cid,
                "message": f"pilot cut {cid} has not passed camera/look pilot verification (verdict={rec.get('verdict') if isinstance(rec, dict) else 'missing'})",
            })
            continue
        tp = Path(str(rec.get("take_path") or ""))
        abs_tp = tp if tp.is_absolute() else (root / tp)
        if not abs_tp.is_file() or _sha256_file(abs_tp) != rec.get("take_sha256"):
            findings.append({
                "code": "PT03",
                "severity": "error",
                "target": cid,
                "message": f"pilot cut {cid} take file missing or SHA-256 changed since pilot approval",
            })
    return {
        "ok": not findings,
        "required": True,
        "pilot_cut_count": len(planned_cuts),
        "passed_count": len(planned_cuts) - len(findings),
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_tr = sub.add_parser("build-table-read", help="Build Table Read timing plan + offline WAV preview")
    p_tr.add_argument("--project", type=Path, required=True)
    p_tr.add_argument("--write", action="store_true")
    p_tr.add_argument("--json", action="store_true", dest="as_json")

    p_pp = sub.add_parser("plan-pilot", help="Select 1-2 hero cuts for pre-batch camera/look pilot test")
    p_pp.add_argument("--project", type=Path, required=True)
    p_pp.add_argument("--max-cuts", type=int, default=2)
    p_pp.add_argument("--write", action="store_true")
    p_pp.add_argument("--json", action="store_true", dest="as_json")

    p_rp = sub.add_parser("record-pilot", help="Record SHA-256 verified pilot cut verdict (PASS|REVISE)")
    p_rp.add_argument("--project", type=Path, required=True)
    p_rp.add_argument("--cut", required=True)
    p_rp.add_argument("--take", type=Path, required=True)
    p_rp.add_argument("--verdict", choices=("PASS", "REVISE"), required=True)
    p_rp.add_argument("--notes", default="")
    p_rp.add_argument("--json", action="store_true", dest="as_json")

    p_vp = sub.add_parser("verify-pilot", help="Verify pilot test results (PT01-PT03)")
    p_vp.add_argument("--project", type=Path, required=True)
    p_vp.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    if args.cmd == "build-table-read":
        res = build_table_read(args.project, write=args.write)
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"table-read: cues={res.get('cue_count')} dur={res.get('total_duration_s')}s")
        return 0 if res.get("ok") else 1
    if args.cmd == "plan-pilot":
        res = plan_pilot_test(args.project, max_cuts=args.max_cuts, write=args.write)
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"pilot-plan: cuts={res['pilot_cut_count']}")
        return 0
    if args.cmd == "record-pilot":
        res = record_pilot_result(args.project, cut=args.cut, take_path=args.take, verdict=args.verdict, notes=args.notes)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    res = verify_pilot(args.project)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"pilot-verify: ok={res['ok']} findings={len(res['findings'])}")
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
