#!/usr/bin/env python3
"""DES-100 r3: Deterministic auto-deriver for rough board `start_source` and `end_state`.

So the user never has to hand-author continuity anchors in `frame_driven` rough mode,
this module computes missing or `TBD` `start_source` and `end_state` values directly from:
  1. Cut ordering, `scene`, `location`, and transition/flf2v markers
  2. `06_prompt/acting-plan-v1.json` (terminal sub-beat / listener reaction state)
  3. `01_story/SCR*.md` (last action / dialogue beat assigned to the cut)
  4. Deterministic row fallback (`characters_visible`, `location`, `props`, `panel_scale`)

Explicit non-empty, non-TBD values already on a row are preserved untouched.

Usage:
  python3 video-preproduction-skills/scripts/rough_board_anchors.py fill \\
    --project <ROOT> [--write] [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any

_SCENE_HEAD_RE = re.compile(r"^##+\s*(S\d{2})\b", re.M)
_DIALOGUE_LINE_RE = re.compile(r"^\s*(?:-\s*)?(D\d{3,})\s*:\s*(.+?)\s*$", re.M)
_FLF2V_CUE_RE = re.compile(
    r"\b(?:flf2v|morph|match[_\s-]?cut|whip[_\s-]?pan|bridge|transition)\b|브리지|전환\s*컷|매치\s*컷",
    re.I,
)


def _scene_code(raw: str) -> str:
    m = re.search(r"(S\d{2,})", str(raw or ""))
    return m.group(1) if m else str(raw or "").strip()


def _parse_scr_index(scr_text: str) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Return ({Dnnn: dialogue text}, {Snn: [action lines]})."""
    dialogue: dict[str, str] = {}
    for m in _DIALOGUE_LINE_RE.finditer(scr_text or ""):
        dialogue[m.group(1)] = m.group(2).strip()

    scene_actions: dict[str, list[str]] = {}
    if not scr_text:
        return dialogue, scene_actions
    heads = list(_SCENE_HEAD_RE.finditer(scr_text))
    for i, hm in enumerate(heads):
        sid = hm.group(1)
        body = scr_text[hm.end() : (heads[i + 1].start() if i + 1 < len(heads) else len(scr_text))]
        body = re.sub(r"```.*?```", "", body, flags=re.S)
        actions: list[str] = []
        for raw_ln in body.splitlines():
            ln = raw_ln.strip()
            if not ln or ln.startswith("#") or ln.startswith("meta:"):
                continue
            if _DIALOGUE_LINE_RE.match(ln):
                continue
            actions.append(re.sub(r"^-\s*", "", ln))
        scene_actions[sid] = actions
    return dialogue, scene_actions


def _acting_plan_tail_for_scene(acting_plan: dict[str, Any] | None, sid: str) -> dict[str, str]:
    """Extract terminal gaze/posture/facial cue for a scene from acting-plan-v1.json."""
    if not isinstance(acting_plan, dict):
        return {}
    plans: list[dict[str, Any]] = []
    if acting_plan.get("format") == "acting-plan-project/1":
        plans = [sp for sp in (acting_plan.get("scenes") or []) if isinstance(sp, dict)]
    elif acting_plan.get("format") == "acting-plan/1":
        plans = [acting_plan]
    target = next((sp for sp in plans if _scene_code(sp.get("scene_id", "")) == sid), None)
    if target is None:
        return {}
    clips = target.get("clips") or []
    if not clips:
        return {}
    shots = (clips[-1] or {}).get("shots") or []
    if not shots:
        return {}
    last_shot = shots[-1]
    out: dict[str, str] = {}
    sbs = last_shot.get("acting_sub_beats") or []
    if sbs:
        last_sb = sbs[-1]
        if last_sb.get("gaze"):
            out["gaze"] = str(last_sb["gaze"]).strip()
        if last_sb.get("physical_action"):
            out["posture"] = str(last_sb["physical_action"]).strip()
        au = last_sb.get("facs_au") or []
        if au:
            out["facs_au"] = "+".join(str(x) for x in au)
    elif isinstance(last_shot.get("listener_reaction"), dict):
        stages = last_shot["listener_reaction"].get("stages") or []
        if stages:
            last_st = stages[-1]
            out["posture"] = str(last_st.get("detail") or last_st.get("state") or "").strip()
            out["gaze"] = str(last_st.get("state") or "off-axis listener hold").strip()
            au = last_st.get("facs_au") or []
            if au:
                out["facs_au"] = "+".join(str(x) for x in au)
    return out


def _is_blank_or_tbd(value: str | None) -> bool:
    s = str(value or "").strip()
    return not s or s.upper() == "TBD" or s == "{}"


def _extract_cut_dialogue_ids(row: dict[str, str]) -> list[str]:
    raw_d = str(row.get("dialogue") or "")
    ids = re.findall(r"\bD\d{3,}\b", raw_d)
    if ids:
        return ids
    raw_dt = str(row.get("dialogue_text") or "").strip()
    if raw_dt.startswith("{"):
        try:
            obj = json.loads(raw_dt)
            if isinstance(obj, dict):
                return [k for k in obj.keys() if re.fullmatch(r"D\d{3,}", str(k))]
        except json.JSONDecodeError:
            pass
    return []


def derive_start_source(row: dict[str, str], prev_row: dict[str, str] | None) -> str:
    """Determine `start_source` automatically without asking the user."""
    gen_mode = str(row.get("generation_mode") or "").strip().lower()
    trans_in = str(row.get("transition_in") or "").strip()
    note = " ".join(str(row.get(k) or "") for k in ("scene_note", "continuity", "cut_motive"))
    if gen_mode == "flf2v" or _FLF2V_CUE_RE.search(trans_in) or _FLF2V_CUE_RE.search(note):
        return "flf2v"
    if prev_row is None:
        return "panel"
    cur_scene = _scene_code(row.get("scene", ""))
    prev_scene = _scene_code(prev_row.get("scene", ""))
    cur_loc = str(row.get("location") or "").strip()
    prev_loc = str(prev_row.get("location") or "").strip()
    if (cur_scene and prev_scene and cur_scene != prev_scene) or (cur_loc and prev_loc and cur_loc != prev_loc):
        return "panel"
    return "prev_tail"


def derive_end_state(
    row: dict[str, str],
    *,
    scr_dialogue: dict[str, str],
    scr_actions: dict[str, list[str]],
    acting_plan: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build a structured 5-key `end_state` anchor JSON from upstream artifacts."""
    sid = _scene_code(row.get("scene", ""))
    chars = str(row.get("characters_visible") or "none").strip() or "none"
    loc = str(row.get("location") or "unspecified").strip() or "unspecified"
    props = str(row.get("props") or "none").strip() or "none"
    scale = str(row.get("panel_scale") or "").strip()
    d_ids = _extract_cut_dialogue_ids(row)
    act_tail = _acting_plan_tail_for_scene(acting_plan, sid)
    actions = scr_actions.get(sid) or []

    position = f"{chars} at {loc}" + (f" ({scale})" if scale else "")
    if act_tail.get("posture"):
        posture = act_tail["posture"]
    elif actions:
        posture = actions[-1][:140]
    elif d_ids and scr_dialogue.get(d_ids[-1]):
        posture = f"holding expression after {d_ids[-1]}"
    else:
        posture = "settled cut-end hold"

    gaze = act_tail.get("gaze") or ("eyeline locked on scene axis" if chars != "none" else "static frame axis")
    hands = "resting or holding referenced props" if props != "none" else "relaxed natural hold"
    state: dict[str, Any] = {
        "position": position,
        "posture": posture,
        "gaze": gaze,
        "hands": hands,
        "props": props,
        "auto_derived": True,
    }
    if act_tail.get("facs_au"):
        state["facs_au"] = act_tail["facs_au"]
    return state


def derive_rough_board_anchors(
    rows: list[dict[str, str]],
    *,
    scr_text: str = "",
    acting_plan: dict[str, Any] | None = None,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Fill missing/TBD `start_source` and `end_state` on every row without altering explicit values."""
    scr_dialogue, scr_actions = _parse_scr_index(scr_text)
    out_rows: list[dict[str, str]] = []
    stats = {"start_source_filled": 0, "end_state_filled": 0, "filled_cuts": []}
    prev_row: dict[str, str] | None = None

    for row in rows:
        updated = dict(row)
        cut_id = str(updated.get("cut") or "").strip()
        cut_changed = False

        if _is_blank_or_tbd(updated.get("start_source")):
            updated["start_source"] = derive_start_source(updated, prev_row)
            stats["start_source_filled"] += 1
            cut_changed = True

        if _is_blank_or_tbd(updated.get("end_state")):
            state = derive_end_state(
                updated,
                scr_dialogue=scr_dialogue,
                scr_actions=scr_actions,
                acting_plan=acting_plan,
            )
            updated["end_state"] = json.dumps(state, ensure_ascii=False)
            stats["end_state_filled"] += 1
            cut_changed = True

        if cut_changed and cut_id:
            stats["filled_cuts"].append(cut_id)
        out_rows.append(updated)
        prev_row = updated

    return out_rows, stats


def _load_optional_inputs(project: Path) -> tuple[str, dict[str, Any] | None]:
    scr_text = ""
    for sub in ("01_story", "01_script"):
        d = project / sub
        if d.is_dir():
            cands = sorted(d.glob("SCR*.md"))
            if cands:
                scr_text = cands[0].read_text(encoding="utf-8", errors="ignore")
                break
    acting_plan: dict[str, Any] | None = None
    ap_path = project / "06_prompt" / "acting-plan-v1.json"
    if ap_path.is_file():
        try:
            data = json.loads(ap_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                acting_plan = data
        except (OSError, json.JSONDecodeError):
            acting_plan = None
    return scr_text, acting_plan


def fill_project_board(project: Path, *, write: bool = False) -> dict[str, Any]:
    index_path = project / "04_board" / "index.csv"
    if not index_path.is_file():
        raise FileNotFoundError(f"Board index not found: {index_path}")
    with index_path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)
    for col in ("start_source", "end_state"):
        if col not in fieldnames:
            fieldnames.append(col)
    scr_text, acting_plan = _load_optional_inputs(project)
    filled_rows, stats = derive_rough_board_anchors(rows, scr_text=scr_text, acting_plan=acting_plan)
    if write and (stats["start_source_filled"] or stats["end_state_filled"]):
        with index_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(filled_rows)
    return {
        "ok": True,
        "written": bool(write and (stats["start_source_filled"] or stats["end_state_filled"])),
        "index_path": str(index_path),
        "row_count": len(filled_rows),
        **stats,
    }


def build_rough_board(
    project: Path,
    *,
    write: bool = False,
    aspect: str = "16:9",
    fps: int = 24,
    audio_path: str = "native",
) -> dict[str, Any]:
    """Deterministically build a 10-column rough board (index.csv + index-header.json) from SCR.md + bible."""
    scr_text, acting_plan = _load_optional_inputs(project)
    if not scr_text:
        raise FileNotFoundError(f"SCR*.md not found under {project}/01_story or 01_script")

    # Parse scene-to-beat map from PLT*.md if present
    beat_by_scene: dict[str, str] = {}
    for sub in ("01_story", "01_script"):
        plt_cands = sorted((project / sub).glob("PLT*.md")) if (project / sub).is_dir() else []
        if plt_cands:
            plt_txt = plt_cands[0].read_text(encoding="utf-8", errors="ignore")
            for bm in re.finditer(r"^##+\s*(B\d{2,})\b(.*?)(?=^##+\s*B\d{2,}\b|\Z)", plt_txt, re.M | re.S):
                bid = bm.group(1)
                for sid in re.findall(r"\bS\d{2,}\b", bm.group(2)):
                    beat_by_scene.setdefault(sid, bid)
            break

    # Parse bible-inventory.json for CHR/LOC/PRP pins
    inv_chars: list[tuple[str, str]] = []
    inv_locs: list[tuple[str, str]] = []
    inv_props: list[tuple[str, str]] = []
    inv_path = project / "02_bible" / "bible-inventory.json"
    if inv_path.is_file():
        try:
            inv = json.loads(inv_path.read_text(encoding="utf-8"))
            for ent in inv.get("entries") or []:
                kind = str(ent.get("kind") or "").upper()
                name = str(ent.get("entity") or "").strip()
                ref = str(ent.get("ref") or "").strip()
                if not ref:
                    continue
                if kind == "CHR":
                    inv_chars.append((name, ref))
                elif kind in ("LOC", "SET", "ENV"):
                    inv_locs.append((name, ref))
                elif kind == "PRP":
                    inv_props.append((name, ref))
        except (OSError, json.JSONDecodeError):
            pass

    # Parse speech-timing durations if present
    timing_dur: dict[str, tuple[float, float]] = {}
    tm_m = re.search(r"```speech-timing\s*\n(.*?)```", scr_text, re.S)
    if tm_m:
        try:
            for item in json.loads(tm_m.group(1)):
                if isinstance(item, dict) and isinstance(item.get("ids"), list):
                    for did in item["ids"]:
                        timing_dur[str(did)] = (float(item.get("start", 0.0)), float(item.get("end", 0.0)))
        except (ValueError, TypeError):
            pass

    heads = list(_SCENE_HEAD_RE.finditer(scr_text))
    raw_rows: list[dict[str, str]] = []
    total_runtime = 0.0
    for idx_h, hm in enumerate(heads):
        sid = hm.group(1)
        body = scr_text[hm.end() : (heads[idx_h + 1].start() if idx_h + 1 < len(heads) else len(scr_text))]
        body_clean = re.sub(r"```.*?```", "", body, flags=re.S)
        lines_in_scene = list(_DIALOGUE_LINE_RE.finditer(body_clean))
        matched_chars = [ref for name, ref in inv_chars if name and name in body_clean] or [ref for _, ref in inv_chars[:2]]
        matched_loc = next((ref for name, ref in inv_locs if name and name in body_clean), inv_locs[0][1] if inv_locs else "LOC-01@v1")
        matched_props = [ref for name, ref in inv_props if name and name in body_clean]
        beat_ref = f"PLT@v1#{beat_by_scene.get(sid, 'B01')}"
        chars_str = ";".join(matched_chars) if matched_chars else "none"
        props_str = ";".join(matched_props) if matched_props else "none"

        if not lines_in_scene:
            raw_rows.append({
                "cut": f"{sid}-C01",
                "scene": f"SCR@v1#{sid}",
                "beats": beat_ref,
                "dialogue_text": "{}",
                "characters_visible": chars_str,
                "location": matched_loc,
                "props": props_str,
                "panel_scale": "MS",
                "start_source": "",
                "end_state": "",
            })
            total_runtime += 4.0
        else:
            # Group consecutive dialogue lines into compact cuts (up to 2 lines per cut, or 1 cut per line for dramatic pacing)
            for c_idx, lm in enumerate(lines_in_scene, start=1):
                did = lm.group(1)
                d_txt = lm.group(2).strip()
                t0, t1 = timing_dur.get(did, (0.0, 0.0))
                if t1 > t0:
                    total_runtime = max(total_runtime, t1)
                else:
                    total_runtime += max(2.5, round(len(d_txt.split()) * 0.45, 1))
                scale = "MCU" if c_idx == 1 else ("ECU" if c_idx == len(lines_in_scene) and len(lines_in_scene) >= 3 else "CU")
                raw_rows.append({
                    "cut": f"{sid}-C{c_idx:02d}",
                    "scene": f"SCR@v1#{sid}",
                    "beats": beat_ref,
                    "dialogue_text": json.dumps({did: d_txt}, ensure_ascii=False),
                    "characters_visible": chars_str,
                    "location": matched_loc,
                    "props": props_str,
                    "panel_scale": scale,
                    "start_source": "",
                    "end_state": "",
                })

    filled_rows, stats = derive_rough_board_anchors(raw_rows, scr_text=scr_text, acting_plan=acting_plan)
    fieldnames = [
        "cut", "scene", "beats", "dialogue_text", "characters_visible",
        "location", "props", "panel_scale", "start_source", "end_state",
    ]
    board_dir = project / "04_board"
    index_path = board_dir / "index.csv"
    header_path = board_dir / "index-header.json"

    header_written = False
    if write:
        board_dir.mkdir(parents=True, exist_ok=True)
        with index_path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(filled_rows)
        if not header_path.is_file():
            hdr = {
                "preprod_mode": "frame_driven",
                "BRF": "BRF@v1",
                "BOR": "BOR@v1",
                "SYN": "SYN@v1",
                "PLT": "PLT@v1",
                "SCR": "SCR@v1",
                "WLD": "WLD@v1",
                "SND": "SND@v1",
                "BMK": ["BMK-01@v1", "BMK-02@v1", "BMK-03@v1"],
                "QAR": ["QAR-1@v1"],
                "runtime_s": round(max(4.0, total_runtime), 1),
                "aspect": aspect,
                "fps": fps,
                "audio_path": audio_path,
            }
            header_path.write_text(json.dumps(hdr, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            header_written = True

    return {
        "ok": True,
        "written": bool(write),
        "header_written": header_written,
        "index_path": str(index_path),
        "row_count": len(filled_rows),
        "estimated_runtime_s": round(max(4.0, total_runtime), 1),
        **stats,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fill", help="Auto-derive missing/TBD start_source and end_state in 04_board/index.csv")
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--write", action="store_true")
    p.add_argument("--json", action="store_true", dest="as_json")

    pb = sub.add_parser("build", help="Deterministically build 10-column rough board (index.csv + header) from SCR.md")
    pb.add_argument("--project", type=Path, required=True)
    pb.add_argument("--aspect", default="16:9")
    pb.add_argument("--fps", type=int, default=24)
    pb.add_argument("--audio-path", default="native")
    pb.add_argument("--write", action="store_true")
    pb.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)

    if args.cmd == "build":
        res = build_rough_board(
            args.project.resolve(),
            write=args.write,
            aspect=args.aspect,
            fps=args.fps,
            audio_path=args.audio_path,
        )
    else:
        res = fill_project_board(args.project.resolve(), write=args.write)
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"rough-board-anchors ({args.cmd}): rows={res['row_count']} "
            f"start_source_filled={res['start_source_filled']} "
            f"end_state_filled={res['end_state_filled']} written={res['written']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
