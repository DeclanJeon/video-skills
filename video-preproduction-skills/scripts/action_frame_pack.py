#!/usr/bin/env python3
"""DES-90: 8/16/32-frame action keyframe pack validator, DES-12 shot exporter, and 24fps impact EDL emitter.

Subcommands:
  lint / validate   Validate AFP01..AFP08 rules against a pack JSON (and optional project board/images).
  export-shots      Export DES-12 compliant action_shots.csv for action_lint.py.
  export-edl        Export action-impact-edl-v1 JSON with 24fps frame quantization & head-trim guidance.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

VALID_TIERS = frozenset((8, 16, 32))
VALID_HOLDS = frozenset((8, 16, 32, 48))
VALID_PHASES = frozenset((
    "anticipation",
    "launch",
    "approach",
    "impact_ecu",
    "recoil",
    "spatial_move",
    "lock_on",
    "finisher",
))
REQUIRED_PHASES = frozenset(("anticipation", "launch", "impact_ecu", "recoil"))
PHASE_TO_ROLE = {
    "anticipation": "setup",
    "launch": "attack",
    "approach": "attack",
    "impact_ecu": "attack",
    "recoil": "reaction",
    "spatial_move": "crisis",
    "lock_on": "setup",
    "finisher": "counter",
}
CUT_RE = re.compile(r"^S(?!00)\d{2}-C(?!00)\d{2}$")
GEN_RE = re.compile(r"^GEN-(?!00)\d{2}$")


def _load_doc(path: Path) -> tuple[int, list[dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("packs"), list):
        fps = int(data.get("fps") or 24)
        return fps, list(data["packs"])
    if isinstance(data, dict) and "tier" in data and isinstance(data.get("frames"), list):
        fps = int(data.get("fps") or 24)
        return fps, [data]
    raise ValueError("pack JSON must contain a pack object or {'packs': [...]}")


def _expand_row_panels(raw: str, cut: str) -> list[str]:
    out: list[str] = []
    for part in (raw or "").split(";"):
        tok = part.strip()
        if not tok:
            continue
        out.append(f"{cut}-{tok}" if re.fullmatch(r"P[1-9]\d*", tok) else tok)
    return out


def _add(findings: list[dict[str, str]], code: str, target: str, message: str) -> None:
    findings.append({"code": code, "target": target, "message": message})


def lint_packs(
    fps: int,
    packs: list[dict[str, Any]],
    *,
    project: Path | None = None,
    check_images: bool = False,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    if fps <= 0:
        _add(findings, "AFP00", "fps", f"fps must be positive, got {fps}")
        return findings
    if not packs:
        _add(findings, "AFP00", "packs", "no action frame packs declared")
        return findings

    board_rows: dict[str, dict[str, str]] = {}
    if project is not None:
        index_path = project / "04_board" / "index.csv"
        if index_path.is_file():
            with index_path.open(newline="", encoding="utf-8-sig") as fh:
                for row in csv.DictReader(fh):
                    cid = (row.get("cut") or "").strip()
                    if cid:
                        board_rows[cid] = row

    for pack in packs:
        pid = str(pack.get("id") or pack.get("pack_id") or "?")
        tier = pack.get("tier")
        frames = pack.get("frames") or []
        if tier not in VALID_TIERS or len(frames) != tier:
            _add(findings, "AFP01", pid, f"tier={tier!r} must be in {sorted(VALID_TIERS)} and match len(frames)={len(frames)}")

        speed_policy = str(pack.get("speed_policy") or "").strip()
        if speed_policy not in ("no_slow_motion", "speed_ramp"):
            _add(findings, "AFP06", pid, f"speed_policy={speed_policy!r} must be 'no_slow_motion' or 'speed_ramp'")

        holds: list[int] = []
        phases: set[str] = set()
        macro_ecu = 0
        prev_look: tuple[str, str, str] | None = None
        gen_counts: dict[str, int] = {}
        gen_zones: dict[str, set[str]] = {}
        cut_frames: dict[str, list[dict[str, Any]]] = {}

        for idx, fr in enumerate(frames, 1):
            fid = f"{pid}:F{idx:02d}"
            hold = fr.get("hold_frames")
            if type(hold) is not int or hold not in VALID_HOLDS:
                _add(findings, "AFP02", fid, f"hold_frames={hold!r} must be one of {sorted(VALID_HOLDS)}")
            else:
                holds.append(hold)

            phase = str(fr.get("phase") or "").strip()
            if phase not in VALID_PHASES:
                _add(findings, "AFP03", fid, f"phase={phase!r} not in {sorted(VALID_PHASES)}")
            else:
                phases.add(phase)

            size = str(fr.get("shot_size") or "").strip().lower()
            angle = str(fr.get("angle") or "").strip().lower()
            move = str(fr.get("camera_move") or "").strip().lower()
            if size in ("macro", "ecu"):
                macro_ecu += 1
            look = (size, angle, move)
            if prev_look is not None and look == prev_look:
                _add(findings, "AFP04", fid, f"consecutive frames share identical (shot_size, angle, camera_move)={look}")
            prev_look = look

            cut = str(fr.get("cut") or "").strip()
            panel = str(fr.get("panel") or "").strip()
            gen = str(fr.get("gen") or "").strip()
            if not CUT_RE.fullmatch(cut):
                _add(findings, "AFP05", fid, f"invalid cut id: {cut!r}")
            if not re.fullmatch(rf"{re.escape(cut)}-P[1-9]\d*", panel):
                _add(findings, "AFP05", fid, f"invalid panel id {panel!r} for cut {cut!r}")
            if not GEN_RE.fullmatch(gen):
                _add(findings, "AFP05", fid, f"invalid gen id: {gen!r}")
            else:
                gen_counts[gen] = gen_counts.get(gen, 0) + 1
                zone = str(fr.get("zone") or "").strip()
                if zone:
                    gen_zones.setdefault(gen, set()).add(zone)
            cut_frames.setdefault(cut, []).append(fr)

            if not str(fr.get("kinetic_cue") or "").strip():
                _add(findings, "AFP06", fid, "kinetic_cue is required (motion blur, sparks, spray, dust, steam)")

            if check_images and project is not None:
                img_path = project / "05_sheet" / "IMG" / f"{panel}.png"
                if not img_path.is_file():
                    _add(findings, "AFP07", fid, f"missing panel image: {img_path.relative_to(project)}")

        if holds:
            fast_share = sum(1 for h in holds if h <= 16) / len(holds)
            micro_share = sum(1 for h in holds if h == 8) / len(holds)
            if fast_share < 0.50:
                _add(findings, "AFP02", pid, f"fast frames (<=16f) ratio {fast_share:.1%} < 50%")
            if micro_share < 0.20:
                _add(findings, "AFP02", pid, f"impact micro-frames (==8f) ratio {micro_share:.1%} < 20%")

        missing_phases = sorted(REQUIRED_PHASES - phases)
        if missing_phases:
            _add(findings, "AFP03", pid, f"missing required biomechanical phases: {missing_phases}")
        if frames and (macro_ecu / len(frames)) < 0.20:
            _add(findings, "AFP03", pid, f"macro/ECU insert ratio {macro_ecu/len(frames):.1%} < 20%")

        for gen, count in sorted(gen_counts.items()):
            if not (2 <= count <= 8):
                _add(findings, "AFP05", f"{pid}:{gen}", f"action GEN spans {count} frames (expected 2..8)")

        if board_rows:
            for cut, flist in cut_frames.items():
                row = board_rows.get(cut)
                if row is None:
                    _add(findings, "AFP08", f"{pid}:{cut}", f"cut {cut} not found in 04_board/index.csv")
                    continue
                expected_panels = [str(f.get("panel") or "").strip() for f in flist]
                board_panels = _expand_row_panels(row.get("panels") or "", cut)
                if board_panels != expected_panels:
                    _add(findings, "AFP08", f"{pid}:{cut}", f"board panels {board_panels} != pack panels {expected_panels}")
                try:
                    board_dur = float(row["t_end"]) - float(row["t_start"])
                except (KeyError, ValueError):
                    _add(findings, "AFP08", f"{pid}:{cut}", "invalid board t_start/t_end")
                    continue
                pack_dur = sum(int(f.get("hold_frames") or 0) for f in flist) / float(fps)
                if abs(board_dur - pack_dur) > 0.15 + 1e-6:
                    _add(findings, "AFP08", f"{pid}:{cut}", f"board duration {board_dur:.3f}s != pack duration {pack_dur:.3f}s (tol 0.15s)")

    return findings


def export_shots(fps: int, packs: list[dict[str, Any]], out_csv: Path) -> int:
    """Aggregate pack frames by cut into DES-12 action_shots.csv."""
    by_cut: dict[str, list[dict[str, Any]]] = {}
    order: list[str] = []
    for pack in packs:
        for fr in pack.get("frames") or []:
            cid = str(fr["cut"])
            if cid not in by_cut:
                by_cut[cid] = []
                order.append(cid)
            by_cut[cid].append(fr)

    fieldnames = [
        "cut", "t_start", "t_end", "segment", "zone", "screen_dir",
        "shot_size", "angle", "camera_move", "threat_in_frame",
        "beat_role", "cause_chain", "lineup",
    ]
    rows: list[dict[str, str]] = []
    cursor = 0.0
    for cid in order:
        flist = by_cut[cid]
        dur = round(sum(int(f["hold_frames"]) for f in flist) / float(fps), 3)
        t_start = round(cursor, 3)
        t_end = round(cursor + dur, 3)
        cursor = t_end
        # Pick representative frame preferring macro/ecu or dynamic angle
        lead = flist[0]
        for f in flist:
            if str(f.get("shot_size", "")).lower() in ("macro", "ecu"):
                lead = f
                break
        phase = str(lead.get("phase") or "approach")
        role = str(lead.get("beat_role") or PHASE_TO_ROLE.get(phase, "attack"))
        cause = str(lead.get("cause_chain") or "anticipation>launch>impact>recoil>trace")
        if role in ("attack", "counter") and cause.count(">") < 3:
            cause = f"{cause}>impact>recoil>trace"
        rows.append({
            "cut": cid,
            "t_start": f"{t_start:.3f}",
            "t_end": f"{t_end:.3f}",
            "segment": str(lead.get("segment") or "action"),
            "zone": str(lead.get("zone") or "alley_center"),
            "screen_dir": str(lead.get("screen_dir") or "L2R"),
            "shot_size": str(lead.get("shot_size") or "ms").lower(),
            "angle": str(lead.get("angle") or "low").lower(),
            "camera_move": str(lead.get("camera_move") or "handheld").lower(),
            "threat_in_frame": str(lead.get("threat_in_frame") or "part").lower(),
            "beat_role": role,
            "cause_chain": cause,
            "lineup": "no",
        })

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def export_edl(fps: int, packs: list[dict[str, Any]], out_json: Path, *, board_index: Path | None = None) -> int:
    """Emit action-impact-edl-v1 JSON with exact 24fps frames and startup head-trim cues."""
    cut_start_frames: dict[str, int] = {}
    if board_index is not None and board_index.is_file():
        with board_index.open(newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                cid = (row.get("cut") or "").strip()
                if cid:
                    cut_start_frames[cid] = int(round(float(row["t_start"]) * fps))

    entries: list[dict[str, Any]] = []
    seen_gens: set[str] = set()
    cursor_by_cut: dict[str, int] = {}
    seq_cursor = 0

    for pack in packs:
        pid = str(pack.get("id") or pack.get("pack_id") or "")
        for idx, fr in enumerate(pack.get("frames") or [], 1):
            cut = str(fr["cut"])
            gen = str(fr["gen"])
            hold = int(fr["hold_frames"])
            if cut in cut_start_frames:
                base_frame = cut_start_frames[cut] + cursor_by_cut.get(cut, 0)
                cursor_by_cut[cut] = cursor_by_cut.get(cut, 0) + hold
            else:
                base_frame = seq_cursor
                seq_cursor += hold
            is_first_in_gen = gen not in seen_gens
            seen_gens.add(gen)
            entries.append({
                "pack_id": pid,
                "frame_index": idx,
                "cut": cut,
                "panel": str(fr["panel"]),
                "gen": gen,
                "phase": str(fr["phase"]),
                "hold_frames": hold,
                "duration_s": round(hold / float(fps), 4),
                "timeline_in_frame": base_frame,
                "timeline_out_frame": base_frame + hold,
                "recommended_source_head_trim_frames": 8 if is_first_in_gen else 0,
                "hit_stop_frames": int(fr.get("hit_stop_frames") or (4 if fr.get("hit_stop") else 0)),
                "kinetic_cue": str(fr.get("kinetic_cue") or ""),
                "speed_policy": str(pack.get("speed_policy") or "no_slow_motion"),
            })

    payload = {
        "schema": "action-impact-edl-v1",
        "fps": fps,
        "total_action_frames": sum(e["hold_frames"] for e in entries),
        "total_action_s": round(sum(e["hold_frames"] for e in entries) / float(fps), 4),
        "entry_count": len(entries),
        "entries": entries,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(entries)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _default_runner(cmd: list[Any]) -> tuple[int, str, str]:
    proc = subprocess.run([str(x) for x in cmd], capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def _build_contact_strip(frames_dir: Path, shot_id: str, out_png: Path, meta: dict[str, Any]) -> None:
    """Create a 3-frame (start / mid / end) annotated visual QA strip (PV07)."""
    from PIL import Image, ImageDraw

    frame_files = sorted(frames_dir.glob("frame_*.png"))
    if not frame_files:
        raise RuntimeError(f"{shot_id}: no rendered frame PNGs found in {frames_dir}")
    idxs = [0, len(frame_files) // 2, len(frame_files) - 1]
    labels = [f"START f000", f"MID f{idxs[1]:03d}", f"END f{idxs[2]:03d}"]
    tw, th = 640, 360
    pad, hdr_h, lbl_h = 12, 42, 28
    canvas = Image.new("RGB", (pad + 3 * (tw + pad), hdr_h + pad + lbl_h + th + pad), (18, 22, 30))
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (pad, 12),
        f"{shot_id} | {meta['engine'].upper()} | {meta['frames']}f @ {meta['fps']}fps ({meta['duration_s']:.2f}s) | sha={meta['plate_sha256'][:12]}",
        fill=(235, 242, 255),
    )
    for col, (fi, lbl) in enumerate(zip(idxs, labels)):
        x = pad + col * (tw + pad)
        y = hdr_h + pad
        draw.rectangle([x, y, x + tw, y + lbl_h], fill=(38, 46, 62))
        draw.text((x + 8, y + 7), lbl, fill=(255, 224, 150))
        with Image.open(frame_files[fi]) as im:
            im = im.convert("RGB")
            im.thumbnail((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (x + (tw - im.width) // 2, y + lbl_h + (th - im.height) // 2))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG", optimize=True)


def render_previs(
    specs_dir: Path,
    out_dir: Path,
    *,
    engine: str = "bonedry",
    max_clip_s: float = 15.0,
) -> list[dict[str, Any]]:
    """Validate CAM-*.json (+ optional .extras.json), render 3D previs MP4 plates, meta JSONs, and 3-frame QA strips."""
    script_root = Path(__file__).resolve().parent
    if str(script_root) not in sys.path:
        sys.path.insert(0, str(script_root))

    import spatial_spec  # noqa: PLC0415
    from previs_v2v import extras_schema, plate as plate_mod  # noqa: PLC0415

    specs_dir = specs_dir.resolve(strict=True)
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    spec_files = sorted(
        p for p in specs_dir.glob("CAM-*.json")
        if not p.name.endswith(".extras.json") and p.parent.name != "drafts"
    )
    if not spec_files:
        raise ValueError(f"no CAM-*.json specs found in {specs_dir}")

    results: list[dict[str, Any]] = []
    for sp in spec_files:
        spec = json.loads(sp.read_text(encoding="utf-8"))
        spec_errors = spatial_spec.validate(spec)
        if spec_errors:
            raise ValueError(f"{sp.name} invalid camera-spatial-1.0 spec: {spec_errors[:5]}")

        extras_cand = sp.with_name(f"{sp.stem}.extras.json")
        extras_path = extras_cand if extras_cand.is_file() else None
        extras_sha: str | None = None
        if extras_path is not None:
            xdata = json.loads(extras_path.read_text(encoding="utf-8"))
            xerrors = extras_schema.validate_extras(xdata)
            if xerrors:
                raise ValueError(f"{extras_path.name} invalid extras schema: {xerrors[:5]}")
            extras_sha = _sha256_file(extras_path)

        resolved_engine, fallback_reason = plate_mod.resolve_engine(engine, extras_path)
        fps = int(spec["fps"])
        res_w, res_h = int(spec["resolution"][0]), int(spec["resolution"][1])
        target = plate_mod.PlateSpec(fps=fps, frames=0, width=res_w, height=res_h)

        for shot in spec["shots"]:
            shot_id = str(shot["id"])
            frames_n = int(shot["duration_frames"])
            raw_frames_dir = out_dir / "previs" / shot_id
            if raw_frames_dir.exists():
                shutil.rmtree(raw_frames_dir)

            mp4_path = plate_mod.render_plate(
                sp, out_dir, shot_id=shot_id, runner=_default_runner,
                engine=resolved_engine, extras=extras_path,
            )
            findings = plate_mod.check_plate(mp4_path, target, max_clip_s=max_clip_s, runner=_default_runner)
            if findings:
                raise RuntimeError(f"{shot_id} plate check failed: {findings}")

            meta = {
                "schema": "previs-plate-meta-v1",
                "shot_id": shot_id,
                "spec": str(sp),
                "spec_sha256": _sha256_file(sp),
                "extras": str(extras_path) if extras_path else None,
                "extras_sha256": extras_sha,
                "engine": resolved_engine,
                "fallback_reason": fallback_reason,
                "fps": fps,
                "resolution": [res_w, res_h],
                "frames": frames_n,
                "duration_s": round(frames_n / float(fps), 4),
                "plate": str(mp4_path),
                "plate_sha256": _sha256_file(mp4_path),
            }
            meta_path = out_dir / f"plate_{shot_id}.meta.json"
            strip_path = out_dir / f"{shot_id}_strip.png"
            _build_contact_strip(raw_frames_dir, shot_id, strip_path, meta)
            meta["strip"] = str(strip_path)
            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            # Clean raw intermediate frame PNGs while retaining MP4, meta JSON, and 3-frame QA strip
            shutil.rmtree(raw_frames_dir, ignore_errors=True)
            results.append(meta)

    raw_root = out_dir / "previs"
    if raw_root.is_dir() and not any(raw_root.iterdir()):
        raw_root.rmdir()
    return results


_SHOT_RANK = {
    "ews": 0, "ws": 1, "fs": 1, "mws": 2, "ms": 2, "mcu": 3, "ots": 3, "cu": 4, "insert": 4, "ecu": 5, "macro": 5,
}
_PHASE_PRIO = {
    "impact_ecu": 5, "finisher": 4, "launch": 4, "recoil": 3,
    "anticipation": 3, "lock_on": 2, "spatial_move": 1, "approach": 1,
}


def _describe_frame_state(fr: dict[str, Any], fps: int) -> str:
    bits = [
        f"{fr.get('shot_size', '').upper()}/{fr.get('angle', '')}",
        str(fr.get("phase") or ""),
    ]
    lw = str(fr.get("lyric_word") or "").strip()
    if lw:
        bits.append(f"lyric='{lw}'")
    cue = str(fr.get("kinetic_cue") or "").strip()
    if cue:
        bits.append(cue)
    return " | ".join(b for b in bits if b)


def _select_anchor_indices(group: list[dict[str, Any]], max_keys: int) -> list[int]:
    if len(group) <= max_keys:
        return list(range(len(group)))
    if max_keys <= 2:
        return [0, len(group) - 1]
    mid_slots = max_keys - 2
    targets = [(len(group) - 1) * (j + 1) / (mid_slots + 1) for j in range(mid_slots)]
    mids = list(range(1, len(group) - 1))
    ranked = sorted(
        mids,
        key=lambda i: (
            -_PHASE_PRIO.get(str(group[i].get("phase") or "").strip().lower(), 0),
            min(abs(i - t) for t in targets),
        ),
    )
    return [0] + sorted(ranked[:mid_slots]) + [len(group) - 1]


def _is_hard_cut_boundary(prev: dict[str, Any], curr: dict[str, Any]) -> bool:
    """True when consecutive frames break zone continuity or jump >=4 shot-scale ranks (e.g. macro <-> ws; avoid morphing via flf2v)."""
    pz, cz = str(prev.get("zone") or "").strip(), str(curr.get("zone") or "").strip()
    if pz and cz and pz != cz:
        return True
    pr = _SHOT_RANK.get(str(prev.get("shot_size") or "").strip().lower())
    cr = _SHOT_RANK.get(str(curr.get("shot_size") or "").strip().lower())
    if pr is not None and cr is not None and abs(pr - cr) >= 4:
        return True
    return False


def compile_packets(
    fps: int,
    packs: list[dict[str, Any]],
    out_json: Path,
    *,
    mode_policy: str = "flf2v_chain",
    max_keyframes: int = 4,
    lang: str = "en",
) -> int:
    """Compile DES-90 8/16/32-frame packs into generation-ready packets without silently dropping intermediate frames.

    mode_policy:
      - 'flf2v_chain': continuous zone segments emit overlapping (F_i -> F_{i+1}) flf2v pairs; isolated hard-cut frames emit i2v.
      - 'keyframe_multi': continuous segments up to max_keyframes (default 4) emit 1 multi-keyframe packet;
                          longer segments keep first/last + highest-phase inflection peaks and fold omitted intermediates into mid_beats.
    """
    # Video generation prompt bridges are unconditionally English.
    is_ko = False
    packets: list[dict[str, Any]] = []
    pkt_num = 0
    for pack in packs:
        pid = str(pack.get("id") or pack.get("pack_id") or "PACK")
        speed_policy = str(pack.get("speed_policy") or "no_slow_motion")
        frames = list(pack.get("frames") or [])
        if not frames:
            continue

        # 1) Split pack into continuous action spans (hard cuts NEVER merged across flf2v/keyframe_multi!)
        spans: list[list[dict[str, Any]]] = [[frames[0]]]
        for fr in frames[1:]:
            if _is_hard_cut_boundary(spans[-1][-1], fr):
                spans.append([fr])
            else:
                spans[-1].append(fr)

        for si, span in enumerate(spans, 1):
            zone = str(span[0].get("zone") or "")
            if len(span) == 1:
                pkt_num += 1
                fr = span[0]
                dur_s = round(int(fr.get("hold_frames") or 8) / float(fps), 3)
                desc = _describe_frame_state(fr, fps)
                prompt_bridge = (
                    f"시작 프레임({fr.get('panel')})에서 출발해 {dur_s:.2f}s 동안 하드컷 임팩트 동작: {desc}. 카메라: {fr.get('camera_move')}. 슬로모션 금지."
                    if is_ko else
                    f"Single hard-cut micro-shot from {fr.get('panel')} ({dur_s:.2f}s): {desc}. Camera: {fr.get('camera_move')}. No slow motion."
                )
                packets.append({
                    "packet_id": f"{pid}-PKT{pkt_num:02d}",
                    "pack_id": pid,
                    "span_index": si,
                    "zone": zone,
                    "mode": "i2v",
                    "hard_cut_isolated": True,
                    "speed_policy": speed_policy,
                    "duration_s": dur_s,
                    "hold_frames": int(fr.get("hold_frames") or 8),
                    "start_frame": fr.get("panel"),
                    "end_frame": None,
                    "keyframe_frames": [fr.get("panel")],
                    "mid_beats": [],
                    "frame_transitions": [],
                    "recommended_head_trim_frames": 0,
                    "prompt_bridge": prompt_bridge,
                })
                continue

            if mode_policy == "keyframe_multi" and max_keyframes >= 3:
                anchor_idxs = _select_anchor_indices(span, max_keyframes)
                anchor_set = set(anchor_idxs)
                dur_s = round(sum(int(f.get("hold_frames") or 8) for f in span) / float(fps), 3)
                # Build pairwise timed transitions between anchored keyframes + folded mid_beats
                transitions: list[dict[str, Any]] = []
                mid_beats: list[dict[str, Any]] = []
                elapsed = 0.0
                cum_times = []
                for f in span:
                    cum_times.append(elapsed)
                    elapsed += int(f.get("hold_frames") or 8) / float(fps)
                for ai in range(len(anchor_idxs) - 1):
                    i0, i1 = anchor_idxs[ai], anchor_idxs[ai + 1]
                    f0, f1 = span[i0], span[i1]
                    t0 = round(cum_times[i0], 2)
                    t1 = round(cum_times[i1] + int(f1.get("hold_frames") or 8) / float(fps), 2)
                    transitions.append({
                        "from": ai + 1,
                        "to": ai + 2,
                        "t_start": t0,
                        "t_end": t1,
                        "action": f"{f0.get('phase')} -> {f1.get('phase')}",
                        "camera_move": f"{f0.get('camera_move')} -> {f1.get('camera_move')}",
                        "kinetic_cue": str(f1.get("kinetic_cue") or f0.get("kinetic_cue") or ""),
                    })
                    for mid_i in range(i0 + 1, i1):
                        if mid_i not in anchor_set:
                            mf = span[mid_i]
                            mid_beats.append({
                                "panel_id": mf.get("panel"),
                                "label": f"{mf.get('panel')} ({mf.get('lyric_word') or mf.get('phase')})",
                                "phase": mf.get("phase"),
                                "t_approx_s": round(cum_times[mid_i], 2),
                                "kinetic_cue": mf.get("kinetic_cue"),
                            })
                pkt_num += 1
                kf_panels = [span[i].get("panel") for i in anchor_idxs]
                lines = [
                    "[" + " -> ".join(f"{'키프레임' if is_ko else 'Keyframe'} {k+1}({p})" for k, p in enumerate(kf_panels)) + "]"
                ]
                for tr in transitions:
                    lines.append(f"{tr['t_start']:.2f}-{tr['t_end']:.2f}s [K{tr['from']}->K{tr['to']}]: {tr['action']}; cam:{tr['camera_move']}; {tr['kinetic_cue']}")
                for mb in mid_beats:
                    lines.append(f"{'중간 경유' if is_ko else 'Mid-beat'}({mb['label']}@{mb['t_approx_s']:.2f}s): {mb['phase']}, {mb['kinetic_cue']}")
                packets.append({
                    "packet_id": f"{pid}-PKT{pkt_num:02d}",
                    "pack_id": pid,
                    "span_index": si,
                    "zone": zone,
                    "mode": "keyframe_multi",
                    "hard_cut_isolated": False,
                    "speed_policy": speed_policy,
                    "duration_s": dur_s,
                    "start_frame": kf_panels[0],
                    "end_frame": kf_panels[-1],
                    "keyframe_frames": kf_panels,
                    "all_span_frames": [f.get("panel") for f in span],
                    "mid_beats": mid_beats,
                    "frame_transitions": transitions,
                    "recommended_head_trim_frames": 8 if si > 1 else 0,
                    "prompt_bridge": "\n".join(lines),
                })
            else:
                # Overlap-chained flf2v pairs (F_i -> F_{i+1}) preserving 100% of intermediate poses!
                for pi in range(len(span) - 1):
                    pkt_num += 1
                    f0, f1 = span[pi], span[pi + 1]
                    hf = int(f0.get("hold_frames") or 8) + int(f1.get("hold_frames") or 8)
                    dur_s = round(hf / float(fps), 3)
                    s_state = _describe_frame_state(f0, fps)
                    e_state = _describe_frame_state(f1, fps)
                    trans = [{
                        "t_start": 0.0,
                        "t_end": dur_s,
                        "action": f"{f0.get('phase')} -> {f1.get('phase')}",
                        "camera_move": f"{f0.get('camera_move')} -> {f1.get('camera_move')}",
                        "kinetic_cue": str(f1.get("kinetic_cue") or f0.get("kinetic_cue") or ""),
                    }]
                    if is_ko:
                        bridge = (
                            f"[시작 프레임 -> 끝 프레임 전환 설계]\n"
                            f"시작 상태({f0.get('panel')}): {s_state}\n"
                            f"0.00-{dur_s:.2f}s 궤적: {trans[0]['action']} (cam:{trans[0]['camera_move']}; {trans[0]['kinetic_cue']})\n"
                            f"도착 상태({f1.get('panel')}): {e_state}"
                        )
                    else:
                        bridge = (
                            f"[Start Frame -> End Frame Transition]\n"
                            f"Start State ({f0.get('panel')}): {s_state}\n"
                            f"0.00-{dur_s:.2f}s Trajectory: {trans[0]['action']} (cam:{trans[0]['camera_move']}; {trans[0]['kinetic_cue']})\n"
                            f"End State ({f1.get('panel')}): {e_state}"
                        )
                    packets.append({
                        "packet_id": f"{pid}-PKT{pkt_num:02d}",
                        "pack_id": pid,
                        "span_index": si,
                        "pair_index": pi + 1,
                        "zone": zone,
                        "mode": "flf2v",
                        "hard_cut_isolated": False,
                        "speed_policy": speed_policy,
                        "duration_s": dur_s,
                        "hold_frames": hf,
                        "start_frame": f0.get("panel"),
                        "end_frame": f1.get("panel"),
                        "keyframe_frames": [f0.get("panel"), f1.get("panel")],
                        "start_state": s_state,
                        "end_state": e_state,
                        "mid_beats": [],
                        "frame_transitions": trans,
                        "recommended_head_trim_frames": 8 if pi > 0 else 0,
                        "prompt_bridge": bridge,
                    })

    doc = {
        "schema": "action-generation-packets-v1",
        "fps": fps,
        "mode_policy": mode_policy,
        "max_keyframes": max_keyframes,
        "packet_count": len(packets),
        "packets": packets,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(packets)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name in ("lint", "validate"):
        p = sub.add_parser(name)
        p.add_argument("--pack", type=Path, required=True)
        p.add_argument("--project", type=Path)
        p.add_argument("--check-images", action="store_true")
        p.add_argument("--json", action="store_true")

    ps = sub.add_parser("export-shots")
    ps.add_argument("--pack", type=Path, required=True)
    ps.add_argument("--out", type=Path, required=True)

    pe = sub.add_parser("export-edl")
    pe.add_argument("--pack", type=Path, required=True)
    pe.add_argument("--out", type=Path, required=True)
    pe.add_argument("--index", type=Path)

    cp = sub.add_parser("compile-packets")
    cp.add_argument("--pack", type=Path, required=True)
    cp.add_argument("--out", type=Path, required=True)
    cp.add_argument("--mode", choices=("flf2v_chain", "keyframe_multi"), default="flf2v_chain")
    cp.add_argument("--max-keyframes", type=int, default=4)
    cp.add_argument("--lang", choices=("ko", "en"), default="en")
    cp.add_argument("--json", action="store_true")

    rp = sub.add_parser("render-previs")
    rp.add_argument("--specs-dir", type=Path, required=True)
    rp.add_argument("--out-dir", type=Path, required=True)
    rp.add_argument("--engine", choices=("bonedry", "auto", "threejs", "blender"), default="bonedry")
    rp.add_argument("--max-clip-s", type=float, default=15.0)
    rp.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "render-previs":
            items = render_previs(args.specs_dir, args.out_dir, engine=args.engine, max_clip_s=args.max_clip_s)
            if args.json:
                print(json.dumps({"ok": True, "count": len(items), "plates": items}, ensure_ascii=False, indent=2))
            else:
                print(f"rendered {len(items)} previs plate(s) to {args.out_dir}")
            return 0
        fps, packs = _load_doc(args.pack)
        if args.cmd in ("lint", "validate"):
            findings = lint_packs(fps, packs, project=args.project, check_images=args.check_images)
            if args.json:
                print(json.dumps({"ok": not findings, "fps": fps, "pack_count": len(packs), "findings": findings}, ensure_ascii=False, indent=2))
            else:
                print("\n".join(f"{f['code']} {f['target']}: {f['message']}" for f in findings) or f"action_frame_pack OK ({len(packs)} packs, {sum(len(p.get('frames') or []) for p in packs)} frames)")
            return int(bool(findings))
        if args.cmd == "export-shots":
            n = export_shots(fps, packs, args.out)
            print(f"exported {n} action cuts to {args.out}")
            return 0
        if args.cmd == "export-edl":
            n = export_edl(fps, packs, args.out, board_index=args.index)
            print(f"exported {n} impact EDL entries to {args.out}")
            return 0
        if args.cmd == "compile-packets":
            n = compile_packets(fps, packs, args.out, mode_policy=args.mode, max_keyframes=args.max_keyframes, lang=args.lang)
            if args.json:
                print(json.dumps({"ok": True, "packet_count": n, "mode": args.mode, "out": str(args.out)}))
            else:
                print(f"compiled {n} generation packets ({args.mode}) to {args.out}")
            return 0
    except (OSError, ValueError, KeyError) as exc:
        print(f"action_frame_pack: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
