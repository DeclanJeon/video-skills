#!/usr/bin/env python3
"""DES-102: Deterministic Screenplay -> High-Density Cinematic Acting & Model-Fit Auto-Planner.

Reads `01_story/SCR*.md` (dialogue lines `Dnnn`, `meta:`, `speech-timing`), resolves the
target video model's `ModelFitSpec` (duration cap, language policy, negative mode, dialect),
draws from the 5 bilingual acting/vocal/camera DBs, and outputs a ready-to-compile
`acting-plan-v1.json` (either 1 long multi-shot clip for 20-45s models or prev_tail-chained
clips for 8-10s models).

Usage:
  python3 video-preproduction-skills/scripts/acting_planner.py plan \\
    --project <ROOT> --model seedance_2_6_flash [--host newtake] [--scene S01] [--write] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from cp2 import cinematic_acting as ca  # noqa: E402
from cp2 import model_fit as mfit  # noqa: E402

SCENE_HEAD_RE = re.compile(r"^##+\s*(S\d{2})\b(.*)$", re.M)
LINE_META_RE = re.compile(r"^\s*(?:-\s*)?(D\d{3})\s*:\s*(.+?)\s*(?:\n\s*meta\s*:\s*(.+))?$", re.M)
TIMING_BLOCK_RE = re.compile(r"```speech-timing\s*\n(.*?)```", re.S)


def _find_screenplay(project: Path) -> Path:
    for sub in ("01_story", "01_script"):
        d = project / sub
        if d.is_dir():
            cands = sorted(d.glob("SCR*.md"))
            if cands:
                return cands[0]
    raise FileNotFoundError(f"SCR*.md not found under {project}/01_story or 01_script")


def _extract_md_section(text: str, heading: str) -> str:
    m = re.search(rf"^##[ \t]+{re.escape(heading)}[ \t]*\r?\n(.*?)(?=^#{{1,2}}[ \t]|\Z)", text, re.M | re.S | re.I)
    return " ".join(m.group(1).split()).strip() if m else ""


def _match_voice_timbre(text: str, vocal_lex: dict[str, Any], *, is_ko: bool) -> str:
    low = text.lower()
    timbres = vocal_lex.get("voice_timbres") or []
    hints = (
        ("weathered_baritone", ("바리톤", "중저음", "거칠", "50대", "40대", "baritone", "gravelly", "weary")),
        ("husky_alto", ("사아", "허스키", "여중음", "성숙", "alto", "husky", "mature woman")),
        ("dry_calm_authority", ("건조", "냉정", "권위", "차분", "calm", "authority", "cold")),
        ("fragile_whisper", ("속삭", "연약", "갈라", "whisper", "fragile")),
        ("tight_tenor", ("20대", "청년", "빠른", "긴장", "tenor", "young")),
    )
    for tid, words in hints:
        if any(w in low for w in words):
            hit = next((t for t in timbres if t.get("id") == tid), None)
            if hit:
                return str(hit.get("label_ko" if is_ko else "label_en") or "")
    return ""


def _load_character_profiles(project: Path, vocal_lex: dict[str, Any], *, is_ko: bool) -> dict[str, dict[str, str]]:
    """Read 02_bible/CHR-*.md anchors and prioritize DES-104 VOC-*.voice-design.json for vocal timbre."""
    profiles: dict[str, dict[str, str]] = {}
    voc_by_chr: dict[str, dict[str, Any]] = {}
    try:
        import voice_design_compiler as vdc  # noqa: PLC0415

        voc_by_chr = vdc.load_voice_design_by_chr(project)
    except Exception:
        voc_by_chr = {}
    for sub in ("02_bible", "02_assets"):
        d = project / sub
        if not d.is_dir():
            continue
        for p in sorted(d.glob("CHR-*.md")):
            text = p.read_text(encoding="utf-8", errors="ignore")
            first_line = (text.splitlines() or [""])[0].lstrip("# ").strip()
            parts_title = re.split(r"\s*[—–]\s*|\s+-\s+", first_line, maxsplit=1)
            raw_name = parts_title[-1].strip() if len(parts_title) > 1 else p.stem
            m_en = re.search(r"\(([A-Za-z][A-Za-z0-9 _\-']{1,40})\)", raw_name)
            ko_name = raw_name.split("(")[0].strip()
            display_en = m_en.group(1).strip() if m_en else ko_name
            anchor = _extract_md_section(text, "anchor_en") or _extract_md_section(text, "anchor")
            voice_sec = _extract_md_section(text, "voice_en") or _extract_md_section(text, "voice") or _extract_md_section(text, "목소리")
            voc_anchor = ""
            if p.stem in voc_by_chr:
                try:
                    import voice_design_compiler as vdc  # noqa: PLC0415

                    nv = vdc.compile_for_native_video(voc_by_chr[p.stem])
                    voc_anchor = str(nv.get("anchor_ko" if is_ko else "anchor_en") or "")
                except Exception:
                    voc_anchor = ""
            timbre = voc_anchor or voice_sec or _match_voice_timbre(f"{first_line} {anchor}", vocal_lex, is_ko=is_ko)
            rec = {"id": p.stem, "name": display_en, "name_ko": ko_name, "anchor": anchor, "voice_timbre": timbre}
            for k_alias in (ko_name, display_en, raw_name, p.stem):
                if k_alias:
                    profiles[k_alias] = rec
    return profiles


def parse_screenplay(scr_text: str) -> dict[str, Any]:
    timing_map: dict[str, dict[str, Any]] = {}
    tm_match = TIMING_BLOCK_RE.search(scr_text)
    if tm_match:
        try:
            for item in json.loads(tm_match.group(1)):
                if isinstance(item, dict) and item.get("ids"):
                    for did in item["ids"]:
                        timing_map[str(did)] = item
        except json.JSONDecodeError:
            pass

    headings = list(SCENE_HEAD_RE.finditer(scr_text))
    scenes: dict[str, dict[str, Any]] = {}
    for idx, match in enumerate(headings):
        sid = match.group(1)
        start = match.end()
        end = headings[idx + 1].start() if idx + 1 < len(headings) else len(scr_text)
        body = scr_text[start:end]
        body_no_fence = TIMING_BLOCK_RE.sub("", body)

        lines: list[dict[str, Any]] = []
        cursor_t = 0.0
        for lm in LINE_META_RE.finditer(body_no_fence):
            did = lm.group(1)
            text = lm.group(2).strip()
            meta_raw = (lm.group(3) or "").strip()
            parts = [p.strip() for p in meta_raw.split("|")] if meta_raw else []
            speaker = parts[0] if len(parts) >= 1 and parts[0] else "Speaker"
            pace = parts[1] if len(parts) >= 2 else ""
            tone = parts[2] if len(parts) >= 3 else ""
            tm = timing_map.get(did)
            if tm and isinstance(tm.get("start"), (int, float)) and isinstance(tm.get("end"), (int, float)):
                t0, t1 = float(tm["start"]), float(tm["end"])
            else:
                est = max(2.0, round(len(text.split()) * 0.45, 1))
                t0, t1 = round(cursor_t, 2), round(cursor_t + est, 2)
            cursor_t = max(cursor_t, t1)
            lines.append({
                "id": did,
                "speaker": speaker,
                "pace": pace,
                "tone": tone,
                "text": text,
                "t_start": t0,
                "t_end": t1,
                "duration_s": round(max(0.5, t1 - t0), 2),
            })

        scenes[sid] = {
            "scene_id": sid,
            "heading": match.group(2).strip(),
            "raw_body": body_no_fence.strip(),
            "lines": lines,
        }
    return {"scenes": scenes, "timing": timing_map}


def _select_recipe(scene_text: str, explicit_id: str | None = None) -> dict[str, Any]:
    recipes = ca.load_arc_recipes()
    if not recipes:
        return {"id": "default", "stages": []}
    if explicit_id and explicit_id != "auto":
        for r in recipes:
            if r.get("id") == explicit_id:
                return r
    low = scene_text.lower()
    best = recipes[0]
    best_score = -1
    for r in recipes:
        cues = r.get("trigger_cues") or []
        score = sum(1 for c in cues if str(c).lower() in low)
        # Prefer anger_to_tearful_collapse when both question and exclamation/em-dash appear in long confrontation
        if r.get("id") == "anger_to_tearful_collapse" and "?" in scene_text and ("!" in scene_text or "—" in scene_text):
            score += 2
        if score > best_score:
            best_score = score
            best = r
    return best


def _select_restraint(preset_id: str | None, recipe: dict[str, Any]) -> dict[str, Any]:
    presets = ca.load_restraint_presets()
    if not presets:
        return {"id": "default", "restraint_flags": ["intimate_drama"]}
    wanted = preset_id if (preset_id and preset_id != "auto") else recipe.get("default_restraint_preset")
    for p in presets:
        if p.get("id") == wanted:
            return p
    return presets[0]


def _select_listener_pattern(recipe: dict[str, Any]) -> dict[str, Any]:
    patterns = ca.load_listener_catalog()
    if not patterns:
        return {"id": "defense_to_shame_aversion", "stages": []}
    scene_types = set(recipe.get("scene_types") or [])
    for pat in patterns:
        if scene_types & set(pat.get("use_when") or []):
            return pat
    return patterns[0]


def _group_speaker_turns(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    turns: list[dict[str, Any]] = []
    for ln in lines:
        if turns and turns[-1]["speaker"] == ln["speaker"]:
            turns[-1]["lines"].append(ln)
            turns[-1]["t_end"] = ln["t_end"]
            turns[-1]["duration_s"] = round(turns[-1]["t_end"] - turns[-1]["t_start"], 2)
        else:
            turns.append({
                "speaker": ln["speaker"],
                "t_start": ln["t_start"],
                "t_end": ln["t_end"],
                "duration_s": ln["duration_s"],
                "lines": [ln],
            })
    return turns


def _extract_word_triggers(line_text: str, *, is_ko: bool, is_final_collapse: bool = False) -> list[dict[str, str]]:
    """Extract word-anchored micro-actions & cut triggers directly from dialogue text."""
    triggers: list[dict[str, str]] = []
    # Em-dash cut trigger -> immediate hard cut right after the word before em-dash
    em_m = re.search(r"([A-Za-z가-힣0-9']+)\s*(?:—|--)\s*$", line_text)
    if em_m:
        triggers.append({
            "phrase": em_m.group(1),
            "when": "after",
            "action": "페이드 없이 즉시 하드컷" if is_ko else "immediate hard cut with no fade",
        })
    # Final collapse question -> brief broken inhale right before the final word
    if is_final_collapse:
        last_m = re.search(r"([A-Za-z가-힣0-9']+)\s*[?.!]*\s*$", line_text)
        if last_m:
            triggers.append({
                "phrase": last_m.group(1),
                "when": "before",
                "action": "짧고 부서진 흡기 후 음량을 낮춰 발음" if is_ko else "brief fractured inhale then drop volume on the final word",
            })
    # Key emphasis phrase in intense confrontation
    for pat, act_ko, act_en in (
        (r"(?:same place for |standing.*?)?(eighteen years)(?!\s+of\s+my\s+life)", "콧망울 확장·목 근육 긴장·상체 미세 전진", "nostrils flare, neck tenses, slight forward lean"),
        (r"(my life|내 인생|내 삶)", "음량 강조 및 짧은 가슴 지목", "vocal emphasis with brief restrained chest gesture"),
        (r"(same spot as you|같은 자리)", "상대 방향으로 고개를 힘껏 한 번 끄덕임", "firm single nod toward the partner"),
    ):
        m = re.search(pat, line_text, re.I)
        if m:
            phrase = m.group(1) if m.lastindex else m.group(0)
            triggers.append({"phrase": phrase, "when": "on", "action": act_ko if is_ko else act_en})
    return triggers


def _build_turn_sub_beats(
    turn: dict[str, Any],
    recipe: dict[str, Any],
    *,
    is_ko: bool,
    vocal_lex: dict[str, Any],
    is_final_collapse: bool = False,
) -> list[dict[str, Any]]:
    stages = list(recipe.get("stages") or [])
    t0, dur = float(turn["t_start"]), float(turn["duration_s"])
    lines = turn["lines"]
    sub_beats: list[dict[str, Any]] = []

    if len(lines) >= 2 and dur >= 6.0:
        # Align each line (or 2-5s group) to progressive recipe stages
        for idx, ln in enumerate(lines):
            st_idx = min(len(stages) - 1, int(idx * len(stages) / max(len(lines), 1))) if stages else 0
            st = stages[st_idx] if stages else {}
            eid = st.get("emotion_id") or "EMO-04"
            intensity = int(st.get("intensity") or 4)
            facs_row = ca.lookup_facs_row(eid, intensity) or {}
            au_codes = ca.parse_au_codes(st.get("facs_au")) or ca.parse_au_codes(facs_row.get("facs_au"))
            vd: dict[str, Any] = {}
            punct_rules = vocal_lex.get("punctuation_pacing_rules") or {}
            if re.search(r"\?.*\?", ln["text"]):
                vd["breath"] = punct_rules.get("double_question", {}).get("rule_ko" if is_ko else "rule_en", "")
            elif "!" in ln["text"]:
                vd["breath"] = punct_rules.get("exclamation_burst", {}).get("rule_ko" if is_ko else "rule_en", "")
            elif re.search(r"(?:—|--|\.\.\.)\s*$", ln["text"]):
                vd["breath"] = punct_rules.get("em_dash_cut", {}).get("rule_ko" if is_ko else "rule_en", "")
            wt = _extract_word_triggers(ln["text"], is_ko=is_ko, is_final_collapse=is_final_collapse and idx == len(lines) - 1)
            sub_beats.append({
                "t": [round(ln["t_start"], 2), round(ln["t_end"], 2)],
                "phase": st.get("phase") or f"beat_{idx + 1}",
                "emotion_id": eid,
                "intensity": intensity,
                "speaker": turn["speaker"],
                "dialogue_id": ln["id"],
                "dialogue_text": ln["text"],
                "physical_action": st.get("physical_ko" if is_ko else "physical_en") or "",
                "facial_muscle": facs_row.get("facial_microaction_ko" if is_ko else "facial_microaction_en") or "",
                "facs_au": au_codes,
                "gaze": st.get("gaze_ko" if is_ko else "gaze_en") or "",
                "tear_policy": st.get("tear_policy") or "forbidden",
                "hold_restrain": st.get("hold_restrain_ko" if is_ko else "hold_restrain_en") or "",
                **({"vocal_dynamics": vd} if vd else {}),
                **({"word_triggers": wt} if wt else {}),
            })
    else:
        # Single short turn: split into 2 stages (restraint -> burst) if recipe has >=2 stages.
        # Normalize t_share across picked stages so a 1-stage slice (e.g. ECU_BREAK 29-30s) spans [0.0, 1.0].
        picked = stages[:2] if len(stages) >= 2 else (stages or [{}])
        raw_shares = [
            st.get("t_share") or [idx / len(picked), (idx + 1) / len(picked)]
            for idx, st in enumerate(picked)
        ]
        if len(picked) == 1:
            norm_shares = [[0.0, 1.0]]
        else:
            s_min = float(raw_shares[0][0])
            s_max = float(raw_shares[-1][1])
            span = s_max - s_min
            if span > 0.001:
                norm_shares = [[(float(sh[0]) - s_min) / span, (float(sh[1]) - s_min) / span] for sh in raw_shares]
            else:
                norm_shares = [[idx / len(picked), (idx + 1) / len(picked)] for idx in range(len(picked))]
        full_line_text = " ".join(x["text"] for x in lines)
        wt_all = _extract_word_triggers(full_line_text, is_ko=is_ko, is_final_collapse=is_final_collapse)
        for idx, st in enumerate(picked):
            share = norm_shares[idx]
            a = round(t0 + dur * float(share[0]), 2)
            e = round(t0 + dur * float(share[1]), 2)
            if e <= a:
                continue
            eid = st.get("emotion_id") or "EMO-04"
            intensity = int(st.get("intensity") or 4)
            facs_row = ca.lookup_facs_row(eid, intensity) or {}
            au_codes = ca.parse_au_codes(st.get("facs_au")) or ca.parse_au_codes(facs_row.get("facs_au"))
            is_last_picked = idx == len(picked) - 1
            sub_beats.append({
                "t": [a, e],
                "phase": st.get("phase") or f"beat_{idx + 1}",
                "emotion_id": eid,
                "intensity": intensity,
                "speaker": turn["speaker"],
                **({"dialogue_id": lines[0]["id"], "dialogue_text": full_line_text} if (is_last_picked and lines and full_line_text) else {}),
                "physical_action": st.get("physical_ko" if is_ko else "physical_en") or "",
                "facial_muscle": facs_row.get("facial_microaction_ko" if is_ko else "facial_microaction_en") or "",
                "facs_au": au_codes,
                "gaze": st.get("gaze_ko" if is_ko else "gaze_en") or "",
                "tear_policy": st.get("tear_policy") or "forbidden",
                "hold_restrain": st.get("hold_restrain_ko" if is_ko else "hold_restrain_en") or "",
                **({"word_triggers": wt_all} if (wt_all and is_last_picked) else {}),
            })
    return sub_beats


def _build_listener_shot(
    listener_name: str,
    offscreen_speaker: str,
    offscreen_side: str,
    t_start: float,
    t_end: float,
    pattern: dict[str, Any],
    *,
    is_ko: bool,
    offscreen_dialogue_text: str = "",
) -> dict[str, Any]:
    dur = max(1.0, t_end - t_start)
    stages_out = []
    for st in pattern.get("stages") or []:
        sh = st.get("t_share") or [0.0, 1.0]
        stages_out.append({
            "t": [round(t_start + dur * float(sh[0]), 2), round(t_start + dur * float(sh[1]), 2)],
            "state": st.get("state_ko" if is_ko else "state_en") or "",
            "detail": st.get("detail_ko" if is_ko else "detail_en") or "",
            "facs_au": ca.parse_au_codes(st.get("facs_au")),
        })
    return {
        "shot_role": "L_CUT_LISTENER",
        "onscreen_subject": listener_name,
        "t": [round(t_start, 2), round(t_end, 2)],
        "listener_reaction": {
            "listener": listener_name,
            "offscreen_speaker": offscreen_speaker,
            "offscreen_direction": offscreen_side,
            "pattern_id": pattern.get("id"),
            "silent_constraint": pattern.get("silent_constraint_ko" if is_ko else "silent_constraint_en") or "",
            **({"offscreen_dialogue_text": offscreen_dialogue_text} if offscreen_dialogue_text else {}),
            "stages": stages_out,
        },
    }


def plan_scene(
    project: Path,
    *,
    model_id: str = "seedance_2_6_flash",
    host: str | None = None,
    scene_id: str | None = None,
    recipe_id: str = "auto",
    restraint_id: str = "auto",
    prompt_language: str | None = None,
) -> dict[str, Any]:
    scr_path = _find_screenplay(project)
    parsed = parse_screenplay(scr_path.read_text(encoding="utf-8"))
    scenes = parsed["scenes"]
    if not scenes:
        raise ValueError(f"No Snn scenes found in {scr_path}")
    sid = scene_id if (scene_id and scene_id in scenes) else next(iter(scenes))
    scene = scenes[sid]
    lines = scene["lines"]

    fit = mfit.resolve_fit(model_id, host=host)
    # All video generation prompts are unconditionally compiled in English
    # (spoken dialogue text stays verbatim in its spoken language).
    is_ko = False

    recipe = _select_recipe(scene["raw_body"], None if recipe_id == "auto" else recipe_id)
    restraint = _select_restraint(restraint_id, recipe)
    listener_pat = _select_listener_pattern(recipe)
    vocal_lex = ca.load_vocal_lexicon()
    chr_profiles = _load_character_profiles(project, vocal_lex, is_ko=is_ko)

    def _disp_speaker(spk: str) -> str:
        return str((chr_profiles.get(spk) or {}).get("name") or spk)

    lines = [{**ln, "speaker": _disp_speaker(ln["speaker"])} for ln in lines]
    speakers = list(dict.fromkeys(ln["speaker"] for ln in lines))
    axis_lock: dict[str, str] = {}
    if len(speakers) >= 2:
        axis_lock = {speakers[0]: "left", speakers[1]: "right"}
    elif len(speakers) == 1:
        axis_lock = {speakers[0]: "center"}

    turns = _group_speaker_turns(lines)
    shots: list[dict[str, Any]] = []
    all_sub_beats: list[dict[str, Any]] = []

    for idx, turn in enumerate(turns):
        t_recipe = recipe
        if idx == 0 and len(turns) >= 2 and turn["duration_s"] <= 6.0:
            # Classic confrontation opener -> suppressed_to_eruption
            t_recipe = _select_recipe(scene["raw_body"], "suppressed_to_eruption")

        # Check if long 2-person monologue contains an em-dash L-cut split point for silent listener shot
        em_idx = next(
            (i for i, ln in enumerate(turn["lines"]) if re.search(r"(?:—|--)\s*$", ln["text"])),
            None,
        )
        if len(speakers) >= 2 and turn["duration_s"] >= 10.0 and em_idx is not None and em_idx >= 1:
            other = next(s for s in speakers if s != turn["speaker"])
            main_lines = turn["lines"][:em_idx]
            lcut_line = turn["lines"][em_idx]
            tail_lines = turn["lines"][em_idx + 1 :]

            main_turn = {**turn, "lines": main_lines, "t_end": main_lines[-1]["t_end"], "duration_s": round(main_lines[-1]["t_end"] - turn["t_start"], 2)}
            main_beats = _build_turn_sub_beats(main_turn, t_recipe, is_ko=is_ko, vocal_lex=vocal_lex)
            all_sub_beats.extend(main_beats)
            main_shot_idx = len(shots) + 1
            shots.append({
                "shot_index": main_shot_idx,
                "shot_role": "OTS_CU",
                "onscreen_subject": turn["speaker"],
                "t": [round(main_turn["t_start"], 2), round(main_turn["t_end"], 2)],
                "acting_sub_beats": main_beats,
                "dialogue_ids": [x["id"] for x in main_lines],
            })
            # L-Cut silent listener shot covering the off-screen em-dash line (re-anchored to Shot 1!)
            lcut_shot = _build_listener_shot(
                other,
                turn["speaker"],
                axis_lock.get(turn["speaker"], "right"),
                lcut_line["t_start"],
                lcut_line["t_end"],
                listener_pat,
                is_ko=is_ko,
                offscreen_dialogue_text=lcut_line["text"],
            )
            lcut_shot_idx = len(shots) + 1
            lcut_shot["shot_index"] = lcut_shot_idx
            lcut_shot["listener_reaction"]["shot_index"] = lcut_shot_idx
            lcut_shot["offscreen_dialogue_ids"] = [lcut_line["id"]]
            prior_other = next((s["shot_index"] for s in shots if s.get("onscreen_subject") == other), None)
            if prior_other:
                lcut_shot["match_shot"] = prior_other
                lcut_shot["listener_reaction"]["match_shot"] = prior_other
            lcut_wt = _extract_word_triggers(lcut_line["text"], is_ko=is_ko)
            if lcut_wt and lcut_shot["listener_reaction"]["stages"]:
                lcut_shot["listener_reaction"]["stages"][-1]["word_triggers"] = lcut_wt
            shots.append(lcut_shot)

            if tail_lines:
                tail_turn = {
                    **turn,
                    "lines": tail_lines,
                    "t_start": tail_lines[0]["t_start"],
                    "t_end": tail_lines[-1]["t_end"],
                    "duration_s": round(tail_lines[-1]["t_end"] - tail_lines[0]["t_start"], 2),
                }
                final_stage = (t_recipe.get("stages") or [{}])[-1]
                tail_beats = _build_turn_sub_beats(
                    tail_turn, {"stages": [final_stage]}, is_ko=is_ko, vocal_lex=vocal_lex, is_final_collapse=True
                )
                ecu_shot_idx = len(shots) + 1
                if tail_beats:
                    tail_beats[0]["shot_index"] = ecu_shot_idx
                    tail_beats[0]["closer_than_shot"] = main_shot_idx
                all_sub_beats.extend(tail_beats)
                shots.append({
                    "shot_index": ecu_shot_idx,
                    "shot_role": "ECU_BREAK",
                    "onscreen_subject": turn["speaker"],
                    "closer_than_shot": main_shot_idx,
                    "t": [round(tail_turn["t_start"], 2), round(tail_turn["t_end"], 2)],
                    "acting_sub_beats": tail_beats,
                    "dialogue_ids": [x["id"] for x in tail_lines],
                })
        else:
            turn_beats = _build_turn_sub_beats(turn, t_recipe, is_ko=is_ko, vocal_lex=vocal_lex)
            all_sub_beats.extend(turn_beats)
            shots.append({
                "shot_index": len(shots) + 1,
                "shot_role": "CU_85MM" if idx == 0 else "OTS_CU",
                "onscreen_subject": turn["speaker"],
                "t": [round(turn["t_start"], 2), round(turn["t_end"], 2)],
                "acting_sub_beats": turn_beats,
                "dialogue_ids": [x["id"] for x in turn["lines"]],
            })

    total_duration_s = round(max((s["t"][1] for s in shots), default=0.0), 2)
    max_dur = fit.get("max_duration_s") or 15.0

    # Package shots into model-fit clips (1 long clip for 30s Seedance, prev_tail split clips for 8s Veo / 10s Kling)
    clips: list[dict[str, Any]] = []
    if total_duration_s <= max_dur + 0.01:
        clips.append({
            "gen": "GEN-01",
            "t_start": 0.0,
            "t_end": total_duration_s,
            "duration_s": total_duration_s,
            "start_source": "initial",
            "shots": shots,
            "carry_au": [],
        })
    else:
        # Split along shot/sub-beat boundaries without exceeding max_dur
        split_entries: list[dict[str, Any]] = []
        for sh in shots:
            sh_dur = round(sh["t"][1] - sh["t"][0], 2)
            if sh_dur <= max_dur + 0.01 or not sh.get("acting_sub_beats"):
                split_entries.append(sh)
            else:
                # Break long shot into sub-beat chunks <= max_dur
                chunk_beats: list[dict[str, Any]] = []
                c_start = sh["acting_sub_beats"][0]["t"][0]
                for sb in sh["acting_sub_beats"]:
                    if chunk_beats and (sb["t"][1] - c_start) > max_dur + 0.01:
                        split_entries.append({
                            **sh,
                            "t": [round(c_start, 2), round(chunk_beats[-1]["t"][1], 2)],
                            "acting_sub_beats": list(chunk_beats),
                            "dialogue_ids": [x["dialogue_id"] for x in chunk_beats if x.get("dialogue_id")],
                        })
                        chunk_beats = []
                        c_start = sb["t"][0]
                    chunk_beats.append(sb)
                if chunk_beats:
                    split_entries.append({
                        **sh,
                        "t": [round(c_start, 2), round(chunk_beats[-1]["t"][1], 2)],
                        "acting_sub_beats": list(chunk_beats),
                        "dialogue_ids": [x["dialogue_id"] for x in chunk_beats if x.get("dialogue_id")],
                    })

        cur_shots: list[dict[str, Any]] = []
        cur_start = split_entries[0]["t"][0] if split_entries else 0.0
        prev_au: list[str] = []
        for entry in split_entries:
            if cur_shots and (entry["t"][1] - cur_start) > max_dur + 0.01:
                idx_gen = len(clips) + 1
                clips.append({
                    "gen": f"GEN-{idx_gen:02d}",
                    "t_start": round(cur_start, 2),
                    "t_end": round(cur_shots[-1]["t"][1], 2),
                    "duration_s": round(cur_shots[-1]["t"][1] - cur_start, 2),
                    "start_source": "initial" if idx_gen == 1 else "prev_tail",
                    "shots": cur_shots,
                    "carry_au": list(prev_au),
                })
                last_sh = cur_shots[-1]
                last_sbs = last_sh.get("acting_sub_beats") or []
                if last_sbs:
                    prev_au = ca.parse_au_codes(last_sbs[-1].get("facs_au"))
                elif isinstance(last_sh.get("listener_reaction"), dict) and last_sh["listener_reaction"].get("stages"):
                    prev_au = ca.parse_au_codes(last_sh["listener_reaction"]["stages"][-1].get("facs_au"))
                cur_shots = []
                cur_start = entry["t"][0]
            cur_shots.append(entry)
        if cur_shots:
            idx_gen = len(clips) + 1
            clips.append({
                "gen": f"GEN-{idx_gen:02d}",
                "t_start": round(cur_start, 2),
                "t_end": round(cur_shots[-1]["t"][1], 2),
                "duration_s": round(cur_shots[-1]["t"][1] - cur_start, 2),
                "start_source": "initial" if idx_gen == 1 else "prev_tail",
                "shots": cur_shots,
                "carry_au": list(prev_au),
            })

    nv_textures = (vocal_lex.get("nonverbal_textures") or {}).get("dramatic_confrontation", {})
    tail_hold_s = float((vocal_lex.get("default_tail_hold_s") or {}).get("dramatic_confrontation", 0.3))
    vocal_dynamics = {
        "arc": recipe.get("label_ko" if is_ko else "label_en") or "",
        "nonverbal_audio": list(nv_textures.get("ko" if is_ko else "en") or []),
        "tail_hold_s": tail_hold_s,
    }

    scene_chr_anchors: dict[str, dict[str, str]] = {}
    for spk in speakers:
        if spk in chr_profiles:
            scene_chr_anchors[spk] = chr_profiles[spk]

    core_mandate = {
        "not_this": "과장된 무대극 연기" if is_ko else "theatrical stage overacting",
        "but_this": recipe.get("label_ko" if is_ko else "label_en") or "",
        "power_source": (
            "잦은 카메라 무빙이나 편집이 아니라 표정·호흡·시선·목소리가 한 층씩 무너지는 데서 나온다"
            if is_ko
            else "layered emotional breakdown through face, breath, gaze, and voice rather than frequent camera moves or flashy cuts"
        ),
    }
    spatial_identity_lock: dict[str, Any] = {
        "invariance_axes": ["face", "age", "wardrobe", "hairstyle", "standing_position"],
    }
    if len(speakers) >= 2:
        spatial_identity_lock.update({
            "distance_m": 1.0,
            "facing": "face_to_face",
            "left": speakers[0],
            "right": speakers[1],
        })

    # DES-105: Directing Stack recommendation + Kuleshov 3-cut pairing for high-intensity scenes
    stack_rec: dict[str, Any] | None = None
    try:
        import directing_stack_engine as _dse_ap  # noqa: PLC0415

        hit = _dse_ap.match_recipe(f"{scene.get('heading', '')} {scene.get('raw_body', '')}")
        if hit:
            stack_rec = {
                "recipe_id": hit["id"],
                "kind": hit["kind"],
                "name_en": hit.get("name_en", ""),
                "compiled_optical_en": hit.get("ai_optical_en", ""),
            }
    except Exception:
        stack_rec = None

    max_int = max((int(sb.get("intensity") or 3) for sb in all_sub_beats), default=3)
    kuleshov_pairing: dict[str, Any] | None = None
    if max_int >= 4 or (stack_rec and stack_rec.get("recipe_id") in ("STK-02", "STK-03", "STK-05", "STK-08", "STK-10")):
        kuleshov_pairing = {
            "enabled": True,
            "principle": "Kuleshov Effect: avoid exaggerated facial melodrama; construct emotional impact across a 3-cut sequence.",
            "sequence": [
                {"step": 1, "shot": "restrained_neutral_CU", "direction": "Hold subtle near-still facial composure with controlled gaze."},
                {"step": 2, "shot": "trigger_object_or_cue_INSERT", "direction": "Cut cleanly to the narrative catalyst (prop, clue, or opposing action)."},
                {"step": 3, "shot": "micro_shift_reaction_CU", "direction": "Return to character with only a single micro-expression shift (blink halt, swallow, or brow lift)."},
            ],
        }

    return {
        "format": "acting-plan/1",
        "doc": "DES-102",
        "scene_id": sid,
        "directing_stack_recommendation": stack_rec,
        "kuleshov_pairing": kuleshov_pairing,
        "screenplay": scr_path.relative_to(project).as_posix() if scr_path.is_relative_to(project) else str(scr_path),
        "target_model": fit["target_model"],
        "host": fit["host"],
        "model_fit": fit,
        "acting_language": "ko" if is_ko else "en",
        "recipe_id": recipe.get("id"),
        "restraint_preset_id": restraint.get("id"),
        "character_anchors": scene_chr_anchors,
        "core_mandate": core_mandate,
        "spatial_identity_lock": spatial_identity_lock,
        "camera_restraint": {
            "lens_mm": restraint.get("lens_mm"),
            "depth_of_field": restraint.get("depth_of_field_ko" if is_ko else "depth_of_field_en"),
            "ots_foreground_ratio": restraint.get("ots_foreground_ratio"),
            "camera_motion": restraint.get("camera_motion_ko" if is_ko else "camera_motion_en"),
            "axis_rule": restraint.get("axis_rule_ko" if is_ko else "axis_rule_en"),
            "edit_rule": restraint.get("edit_rule_ko" if is_ko else "edit_rule_en"),
        },
        "spatial_axis_180": axis_lock,
        "vocal_dynamics": vocal_dynamics,
        "acting_restraints": list(restraint.get("restraint_flags") or ["intimate_drama"]),
        "total_duration_s": total_duration_s,
        "clip_count": len(clips),
        "clips": clips,
    }


def plan_project(
    project: Path,
    *,
    model_id: str = "seedance_2_6_flash",
    host: str | None = None,
    recipe_id: str = "auto",
    restraint_id: str = "auto",
    prompt_language: str | None = None,
) -> dict[str, Any]:
    """Plan ALL Snn scenes in SCR.md into one unified acting-plan-project/1 document with global GEN IDs."""
    scr_path = _find_screenplay(project)
    parsed = parse_screenplay(scr_path.read_text(encoding="utf-8"))
    scene_ids = list(parsed["scenes"].keys())
    if not scene_ids:
        raise ValueError(f"No Snn scenes found in {scr_path}")

    scene_plans: list[dict[str, Any]] = []
    clips_by_gen: dict[str, dict[str, Any]] = {}
    all_chr_anchors: dict[str, dict[str, str]] = {}
    gen_counter = 0
    for sid in scene_ids:
        sp = plan_scene(
            project,
            model_id=model_id,
            host=host,
            scene_id=sid,
            recipe_id=recipe_id,
            restraint_id=restraint_id,
            prompt_language=prompt_language,
        )
        all_chr_anchors.update(sp.get("character_anchors") or {})
        renumbered = []
        for cl in sp.get("clips") or []:
            gen_counter += 1
            gid = f"GEN-{gen_counter:02d}"
            cl_copy = {**cl, "gen": gid}
            renumbered.append(cl_copy)
            clips_by_gen[gid] = {"scene_id": sid, "clip": cl_copy}
        sp["clips"] = renumbered
        scene_plans.append(sp)

    first = scene_plans[0]
    return {
        "format": "acting-plan-project/1",
        "doc": "DES-102",
        "screenplay": first["screenplay"],
        "target_model": first["target_model"],
        "host": first["host"],
        "model_fit": first["model_fit"],
        "acting_language": first["acting_language"],
        "scene_count": len(scene_plans),
        "total_clip_count": gen_counter,
        "character_anchors": all_chr_anchors,
        "scenes": scene_plans,
        "clips_by_gen": clips_by_gen,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="Generate deterministic high-density acting plan from SCR.md")
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--model", default="seedance_2_6_flash")
    p.add_argument("--host", default=None)
    p.add_argument("--scene", default=None)
    p.add_argument("--all-scenes", action="store_true", help="Plan every Snn scene in SCR.md into one unified acting-plan-v1.json")
    p.add_argument("--recipe", default="auto")
    p.add_argument("--restraint", default="auto")
    p.add_argument("--lang", choices=("ko", "en"), default=None)
    p.add_argument("--write", action="store_true")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)

    project = args.project.resolve()
    if args.all_scenes:
        plan = plan_project(
            project,
            model_id=args.model,
            host=args.host,
            recipe_id=args.recipe,
            restraint_id=args.restraint,
            prompt_language=args.lang,
        )
    else:
        plan = plan_scene(
            project,
            model_id=args.model,
            host=args.host,
            scene_id=args.scene,
            recipe_id=args.recipe,
            restraint_id=args.restraint,
            prompt_language=args.lang,
        )
    if args.write:
        out_path = project / "06_prompt" / "acting-plan-v1.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.as_json:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    elif args.all_scenes:
        print(
            f"acting-plan: {plan['scene_count']} scene(s) model={plan['target_model']} "
            f"lang={plan['acting_language']} clips={plan['total_clip_count']}"
        )
    else:
        print(
            f"acting-plan: {plan['scene_id']} model={plan['target_model']} "
            f"lang={plan['acting_language']} recipe={plan['recipe_id']} "
            f"total={plan['total_duration_s']}s clips={plan['clip_count']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
