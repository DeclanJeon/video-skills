#!/usr/bin/env python3
"""DES-106 Axis C: Pair Prompting Compiler (Reverse-Shot 4-Axis Mirror, Cut-on-Action Overlap,
Match Cut, Occlusion Wipe) & Unified Shot Prompt Ledger (`06_prompt/prompt-ledger-v1.json`).

Ensures Shot A and Shot B interlock seamlessly across editorial cut points:
  1. `reverse-shot`: mirrors 4 spatial/lighting axes + Scene Lock Block left/right polarity.
  2. `cut-on-action`: builds paired 0.5s motion overlap onset + mid-motion continuation.
  3. `match-cut`: locks center-frame geometric anchor across two objects/locations.
  4. `occlusion-wipe`: creates full-lens foreground pillar/object wipe out -> wipe in illusion.
  5. `export-ledger`: consolidates board + image/video/audio prompts + state_delta + post_notes
     into `06_prompt/prompt-ledger-v1.json`.

Usage:
  python3 video-preproduction-skills/scripts/pair_prompt_compiler.py reverse-shot --speaker-a "..." --speaker-b "..." --key-light-a front-left --scene-lock "..." [--json]
  python3 video-preproduction-skills/scripts/pair_prompt_compiler.py export-ledger --project <ROOT> [--write] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any

_KEY_LIGHT_MIRROR = {
    "front-left": "back-right rim",
    "front-right": "back-left rim",
    "upper-left": "upper-right rim",
    "upper-right": "upper-left rim",
    "left": "right",
    "right": "left",
    "back-left": "front-right key",
    "back-right": "front-left key",
}


def mirror_scene_lock_block(scene_lock: str) -> str:
    """Invert top-left/bottom-right/left/right lighting directions inside a Scene Lock Block for reverse shots."""
    if not scene_lock:
        return ""
    tokens = [
        ("top-left", "__TMP_TR__"), ("top-right", "top-left"), ("__TMP_TR__", "top-right"),
        ("upper-left", "__TMP_UR__"), ("upper-right", "upper-left"), ("__TMP_UR__", "upper-right"),
        ("bottom-left", "__TMP_BR__"), ("bottom-right", "bottom-left"), ("__TMP_BR__", "bottom-right"),
        ("front-left", "__TMP_FR__"), ("front-right", "front-left"), ("__TMP_FR__", "front-right"),
        ("back-left", "__TMP_BKR__"), ("back-right", "back-left"), ("__TMP_BKR__", "back-right"),
        ("from the left", "__TMP_FL__"), ("from the right", "from the left"), ("__TMP_FL__", "from the right"),
    ]
    out = scene_lock
    for src, dst in tokens:
        out = re.sub(re.escape(src), dst, out, flags=re.I)
    return out


def compile_reverse_shot_pair(
    *,
    speaker_a: str,
    speaker_b: str,
    key_light_a: str = "front-left",
    light_source: str = "warm lantern light",
    scene_lock: str = "",
) -> dict[str, Any]:
    """Generate 4-axis mirror-locked Reverse-Shot pair (Position, Eyeline, Key Light, Foreground OTS Shoulder)."""
    kl_a = key_light_a.strip().lower()
    kl_b = _KEY_LIGHT_MIRROR.get(kl_a, "back-right rim")
    lock_a = f" [Scene Lock: {scene_lock.strip()}]" if scene_lock.strip() else ""
    lock_b_txt = mirror_scene_lock_block(scene_lock.strip())
    lock_b = f" [Scene Lock: {lock_b_txt}]" if lock_b_txt else ""

    shot_a = (
        f"Over-the-shoulder medium close-up, 85mm lens. {speaker_a} is positioned on the left third of the frame, "
        f"looking slightly off-camera right just past the right edge of the lens. "
        f"Blurred dark shoulder of {speaker_b} occupies the right foreground. "
        f"Motivated {light_source} strikes from {kl_a}.{lock_a}"
    )
    shot_b = (
        f"Reverse over-the-shoulder medium close-up, 85mm lens. {speaker_b} is positioned on the right third of the frame, "
        f"looking slightly off-camera left just past the left edge of the lens. "
        f"Blurred dark shoulder of {speaker_a} occupies the left foreground. "
        f"Motivated {light_source} wraps as {kl_b}.{lock_b}"
    )
    return {
        "format": "pair-prompt/1",
        "pair_type": "reverse_shot",
        "axes_mirrored": ["screen_position", "eyeline_angle", "key_light_direction", "foreground_shoulder"],
        "shot_a": {"speaker": speaker_a, "position": "left_third", "eyeline": "off_camera_right", "key_light": kl_a, "prompt_en": shot_a},
        "shot_b": {"speaker": speaker_b, "position": "right_third", "eyeline": "off_camera_left", "key_light": kl_b, "prompt_en": shot_b},
    }


def compile_cut_on_action_pair(
    *,
    subject: str,
    action_onset: str,
    action_impact: str,
    screen_direction: str = "from right to left",
    overlap_s: float = 0.5,
) -> dict[str, Any]:
    """Generate paired Cut-on-Action prompts with explicit >=0.5s mid-motion overlap."""
    shot_a = (
        f"Wide full shot, 35mm lens. {subject} steps forward and initiates {action_onset} moving {screen_direction}, "
        f"accelerating smoothly past the midpoint of the arc (cut at peak mid-motion with {overlap_s}s overlap handle)."
    )
    shot_b = (
        f"Tight close-up reaction angle, 50mm lens, 90-degree shutter. Mid-motion, {subject} continues {action_onset} "
        f"moving {screen_direction}, culminating decisively in {action_impact}."
    )
    return {
        "format": "pair-prompt/1",
        "pair_type": "cut_on_action",
        "overlap_s": overlap_s,
        "screen_direction": screen_direction,
        "shot_a": {"phase": "onset_to_midpoint", "prompt_en": shot_a},
        "shot_b": {"phase": "midpoint_to_impact", "prompt_en": shot_b},
    }


def compile_match_cut_pair(*, object_a: str, object_b: str, reveal_b: str) -> dict[str, Any]:
    """Generate center-frame geometric Match Cut pair."""
    shot_a = f"Smooth dolly push-in until {object_a} fills the exact geometric center of the frame."
    shot_b = f"Opens with {object_b} filling the exact same geometric center and scale, then camera pulls back smoothly to reveal {reveal_b}."
    return {
        "format": "pair-prompt/1",
        "pair_type": "match_cut",
        "shot_a": {"anchor_object": object_a, "prompt_en": shot_a},
        "shot_b": {"anchor_object": object_b, "prompt_en": shot_b},
    }


def compile_occlusion_wipe_pair(*, occluder: str, direction: str, reveal_scene_b: str) -> dict[str, Any]:
    """Generate hidden one-take Occlusion Wipe pair (Shot A dark wipe across lens -> Shot B reverse reveal)."""
    d_out = direction.strip().lower() or "right"
    d_in = "left" if d_out == "right" else "right"
    shot_a = (
        f"Camera pans briskly {d_out} as {occluder} sweeps directly across the lens, "
        f"filling the entire frame in dark foreground motion blur during the final 0.4 seconds."
    )
    shot_b = (
        f"Opens completely obscured by dark blurred {occluder} sliding smoothly out to the {d_in}, "
        f"seamlessly revealing {reveal_scene_b}."
    )
    return {
        "format": "pair-prompt/1",
        "pair_type": "occlusion_wipe",
        "shot_a": {"wipe_direction": d_out, "prompt_en": shot_a},
        "shot_b": {"reveal_direction": d_in, "prompt_en": shot_b},
    }


def export_prompt_ledger(project: Path, *, write: bool = False) -> dict[str, Any]:
    """Consolidate per-cut image/video/audio prompts, state_delta, and post_notes into 06_prompt/prompt-ledger-v1.json."""
    root = project.resolve()
    board_path = root / "04_board" / "index.csv"
    rows: list[dict[str, str]] = []
    if board_path.is_file():
        with board_path.open(newline="", encoding="utf-8-sig") as fh:
            rows = [r for r in csv.DictReader(fh) if (r.get("cut") or "").strip()]

    entries: list[dict[str, Any]] = []
    for row in rows:
        cid = row["cut"].strip()
        sc = (row.get("scene") or cid.split("-")[0]).strip()
        try:
            dur = round(max(0.5, float(row["t_end"]) - float(row["t_start"])), 2) if row.get("t_start") and row.get("t_end") else 4.0
        except ValueError:
            dur = 4.0
        ss = (row.get("start_source") or "ref_frame").strip().lower()
        gen_path = "I2V_FirstLastFrame" if ss == "flf2v" else ("V2V_Previs" if (row.get("render_mode") or "").lower() == "previs_v2v" else "I2V_StartFrame")
        chrs = [c.strip() for c in re.split(r"[;,|]", str(row.get("characters_visible") or "")) if c.strip()]
        entries.append({
            "shot_id": cid,
            "scene_id": sc,
            "duration_sec": dur,
            "generation_path": gen_path,
            "scene_lock_ref": f"SCENE_LOCK_{sc}_{(row.get('location') or 'LOC').strip()}",
            "character_refs": chrs,
            "state_delta": (row.get("end_state") or row.get("state_delta") or "").strip(),
            "image_prompt": (row.get("image_prompt_en") or "").strip(),
            "video_prompt": (row.get("video_prompt_en") or row.get("note") or "").strip(),
            "audio_prompt": "Raw diegetic sound only (dialogue, breath, room tone, foley, synced SFX); no OST, no BGM.",
            "post_notes": (row.get("post_notes") or "Apply 3-5ms audio micro-fades; match color scopes; add unified 15% film grain.").strip(),
        })

    doc: dict[str, Any] = {
        "format": "prompt-ledger/1",
        "doc": "DES-106",
        "project": root.name,
        "shot_count": len(entries),
        "shots": entries,
    }
    if write:
        dest = root / "06_prompt" / "prompt-ledger-v1.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        doc["written_path"] = str(dest)
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("reverse-shot")
    pr.add_argument("--speaker-a", required=True)
    pr.add_argument("--speaker-b", required=True)
    pr.add_argument("--key-light-a", default="front-left")
    pr.add_argument("--scene-lock", default="")
    pr.add_argument("--json", action="store_true", dest="as_json")

    pl = sub.add_parser("export-ledger")
    pl.add_argument("--project", type=Path, required=True)
    pl.add_argument("--write", action="store_true")
    pl.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    if args.cmd == "reverse-shot":
        res = compile_reverse_shot_pair(
            speaker_a=args.speaker_a, speaker_b=args.speaker_b,
            key_light_a=args.key_light_a, scene_lock=args.scene_lock,
        )
    else:
        res = export_prompt_ledger(args.project, write=args.write)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
