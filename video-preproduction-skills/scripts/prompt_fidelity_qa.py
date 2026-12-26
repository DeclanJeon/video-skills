#!/usr/bin/env python3
"""Mandatory Preproduction Scene Prompt Fidelity QA Gate & Auto-Refine Loop (`PQA01`-`PQA05`).

Every compiled video generation prompt under `06_prompt/` MUST pass at least one
recorded QA pass with **scene reproduction fidelity >= 95.0%** and **zero hard blockers**
before production entry (`project_pre_to_pro.py`) or request preparation (`production/bindings.py`).

10 Weighted Scene Fidelity Dimensions (100 points total):
  1. D1 English Prompt Integrity (12 pts, hard fail on AD05 >=15% CJK outside quotes)
  2. D2 Spoken Dialogue Verbatim Fidelity (15 pts, hard fail if any required Dnnn missing)
  3. D3 Non-OST Sound Default & OST/BGM Exclusion (12 pts, hard fail PQA05)
  4. D4 Character Voice Reference Consistency (12 pts, hard fail PQA04 if ref asset unbound)
  5. D5 Cast Identity, Wardrobe & Zero Internal ID Leak (12 pts, hard fail on ID leak)
  6. D6 Spatial Setting, Lighting & 180-Degree Axis (8 pts)
  7. D7 Action, Camera & Beat Choreography (10 pts)
  8. D8 Acting, FACS / Micro-Expression & Restraint Fidelity (8 pts)
  9. D9 Clean-Frame & Reference-Grid Guards (6 pts)
 10. D10 Model-Fit Budget & End-State Continuity (5 pts)

Lint / Gate codes:
  PQA01  error  mandatory prompt QA report (06_prompt/prompt-qa-report-v1.json) missing
  PQA02  error  compiled prompt modified after QA (SHA-256 mismatch); re-run QA
  PQA03  error  scene reproduction fidelity score < 95.0% threshold; revise and re-QA
  PQA04  error  speaking character has available voice reference asset on disk but is unbound
  PQA05  error  non-OST diegetic sound layer or explicit no-OST/no-BGM exclusion missing

Usage:
  python3 video-preproduction-skills/scripts/prompt_fidelity_qa.py check --project <ROOT> [--min-score 95] [--write] [--json]
  python3 video-preproduction-skills/scripts/prompt_fidelity_qa.py qa-loop --project <ROOT> [--min-score 95] [--max-rounds 3] [--json]
  python3 video-preproduction-skills/scripts/prompt_fidelity_qa.py verify --project <ROOT> [--min-score 95] [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from cp2 import acting_density_lint as adl  # noqa: E402
from cp2 import model_fit as mfit  # noqa: E402
from cp2.prompt_parse import INTERNAL_ID  # noqa: E402
import voice_design_compiler as vdc  # noqa: E402

REPORT_REL = "06_prompt/prompt-qa-report-v1.json"
DEFAULT_MIN_SCORE = 95.0

_NO_OST_BGM_RE = re.compile(
    r"\b(?:no\s+(?:bgm|ost|background\s+music|background\s+score|cinematic\s+score|score|music|soundtrack))\b",
    re.I,
)
_DIEGETIC_SOUND_RE = re.compile(
    r"(?:<[^>\n]{2,}>|\b(?:sound|sfx|foley|ambien(?:ce|t)|room\s+tone|breath(?:ing)?|footsteps?|rustl|rain|wind|crickets?|birds?|clock|hum|whisper|swallow|inhale|exhale|diegetic|natural\s+audio|synchronized\s+audio|exact-frame\s+sfx)\b)",
    re.I,
)
_VOICE_SLOT_RE = re.compile(
    r"(?:@audio\s*\d+|audio\s+\d+|in\s+the\s+voice\s+of\s+audio|voice\s+timbre|<<<audio_\d+>>>|<audio_\d+>|\bvoice\s+sample\b|baritone|alto|tenor|soprano|register|gravelly|husky|breathy)",
    re.I,
)
_INVARIANCE_RE = re.compile(
    r"\b(?:same\s+face|invariant|no\s+face\s+drift|keep\s+the\s+same|consistent\s+(?:face|appearance|identity)|zero\s+drift|no\s+drift|cast\s+lock|only\s+the\s+listed\s+subjects)\b",
    re.I,
)
_AXIS_LIGHT_RE = re.compile(
    r"\b(?:180[- ]?degree|axis|eyeline|screen[- ]?(?:left|right)|left\s+and\s+right|face-to-face|over-the-shoulder|lighting|light|daylight|tungsten|backlit|palette|color\s+temperature|space\s*&\s*light)\b",
    re.I,
)
_ACTION_CAM_RE = re.compile(
    r"\b(?:close-?up|medium|wide|ecu|mcu|ots|\d{2,3}mm|push-?in|pull\s+back|pan|tilt|track|dolly|static|handheld|shot\s+\d+|beat\s+\d+|\d+(?:\.\d+)?\s*[-–]\s*\d+(?:\.\d+)?s)\b",
    re.I,
)
_VAGUE_BUZZ_RE = re.compile(r"\b(?:epic|insane|masterpiece|best\s+quality|ultra\s+8k|hyperrealistic\s+8k)\b", re.I)
_ACTING_RE = re.compile(
    r"\b(?:facs|au\d{1,2}|brow|eyelid|jaw|lip|gaze|breath|swallow|nostril|chin|trembl|vocal|tone|restraint|no\s+theatrical|micro-?expression|performance|emotion|expression|clench|stare|squint|tear)\b",
    re.I,
)
_CLEAN_FRAME_RE = re.compile(
    r"\b(?:no\s+(?:subtitles?|captions?|readable\s+text|text|watermarks?|logos?))\b",
    re.I,
)
_GRID_GUARD_RE = re.compile(
    r"\b(?:character\s+sheet\s+grid|split[- ]?screen|multiple\s+poses|reference\s+grid|sheet\s+background)\b",
    re.I,
)
_CONTINUITY_RE = re.compile(
    r"\b(?:end\s+frame|hold\s+final|hard[- ]?cut|continuity|next\s+clip|next\s+shot|previous\s+clip|last\s+frame|first\s+frame|seamlessly|transition)\b",
    re.I,
)
_SPEECH_LANG_RE = re.compile(r"\b(?:speaks?|whispers?|shouts?|asks?|replies?)\s+in\s+[A-Z][a-z]+\s*:", re.I)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _load_scr_dialogue_map(project: Path) -> dict[str, str]:
    """Extract Dnnn -> verbatim dialogue text from 01_story/SCR*.md (speech-timing or bullet lines)."""
    out: dict[str, str] = {}
    for sub in ("01_story", "01_script"):
        d = project / sub
        if not d.is_dir():
            continue
        cands = sorted(d.glob("SCR*.md"))
        if not cands:
            continue
        raw = cands[0].read_text(encoding="utf-8", errors="ignore")
        tm = re.search(r"```speech-timing\s*\n(.*?)```", raw, re.S)
        if tm:
            try:
                for item in json.loads(tm.group(1)):
                    if isinstance(item, dict) and item.get("ids") and item.get("text"):
                        for did in item["ids"]:
                            out[str(did).strip()] = str(item["text"]).strip()
            except json.JSONDecodeError:
                pass
        for m in re.finditer(r"^\s*(?:[-*]\s+)?(D\d{3})\s*:\s*(.+?)\s*$", raw, re.M):
            did = m.group(1).strip()
            if did in out:
                continue
            val = m.group(2).strip().strip('"“”「」')
            if ":" in val and len(val.split(":", 1)[0].strip()) <= 24:
                val = val.split(":", 1)[1].strip().strip('"“”「」')
            if val:
                out[did] = val
        break
    return out


def discover_compiled_packets(project: Path) -> list[dict[str, Any]]:
    """Find every compiled video prompt packet (`VPR-*.map.json` + compiled txt or VPR-*.md) in 06_prompt/."""
    root = project.resolve()
    pdir = root / "06_prompt"
    if not pdir.is_dir():
        return []
    packets: list[dict[str, Any]] = []
    for map_path in sorted(pdir.glob("VPR-*.map.json")):
        stem = map_path.name[: -len(".map.json")]
        compiled_cands = sorted(pdir.glob(f"{stem}.*.compiled.txt"))
        vpr_md = pdir / f"{stem}.md"
        prompt_path = compiled_cands[0] if compiled_cands else (vpr_md if vpr_md.is_file() else None)
        if prompt_path is None:
            continue
        side = _read_json(map_path)
        packets.append({
            "packet_id": stem,
            "gen": str(side.get("gen") or stem),
            "map_path": map_path,
            "prompt_path": prompt_path,
            "side": side,
        })
    return packets


def _required_dialogue_ids(side: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for sh in side.get("shots") or []:
        if not isinstance(sh, dict):
            continue
        if sh.get("cut_audio_path") in ("separate", "silent") or sh.get("silent_cut") is True:
            continue
        for seg in sh.get("segments") or []:
            if not isinstance(seg, dict):
                continue
            spk = str(seg.get("speaker") or "").upper()
            if spk.startswith("NAR"):
                continue
            for did in seg.get("dialogue") or []:
                s = str(did).strip()
                if s and s not in out:
                    out.append(s)
    return out


def _speaking_chr_ids(side: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for sh in side.get("shots") or []:
        if not isinstance(sh, dict):
            continue
        if sh.get("cut_audio_path") in ("separate", "silent") or sh.get("silent_cut") is True:
            continue
        for seg in sh.get("segments") or []:
            if not isinstance(seg, dict) or not (seg.get("dialogue") or []):
                continue
            cands = list(seg.get("speakers") or [])
            if seg.get("speaker"):
                cands.append(seg["speaker"])
            for c in cands:
                cid = str(c).split("@", 1)[0].strip().upper()
                if cid.startswith("CHR-") and cid not in out:
                    out.append(cid)
    return out


def _visible_chr_ids(side: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for sh in side.get("shots") or []:
        if not isinstance(sh, dict):
            continue
        for c in sh.get("characters_visible") or []:
            cid = str(c).split("@", 1)[0].strip().upper()
            if cid.startswith("CHR-") and cid not in out:
                out.append(cid)
    return out


def score_prompt_fidelity(
    prompt_text: str,
    side: dict[str, Any],
    *,
    project: Path | None = None,
    scr_dialogue: dict[str, str] | None = None,
    discovered_voices: dict[str, dict[str, Any]] | None = None,
    voice_designs: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Score a single compiled video generation prompt on 10 scene reproduction fidelity dimensions (0-100%)."""
    text = prompt_text or ""
    dims: dict[str, dict[str, Any]] = {}
    hard_blockers: list[dict[str, str]] = []
    fix_actions: list[str] = []

    def _block(code: str, message: str) -> None:
        hard_blockers.append({"code": code, "severity": "error", "message": message})

    audio_path = str(side.get("audio_path") or "native").lower()
    is_previs = str(side.get("generation_mode") or "").lower() == "video_edit"
    is_silent_override = audio_path == "silent" and not side.get("non_silent_enforced", True)

    # D1. English Prompt Integrity (12 pts)
    cjk_ratio = adl._cjk_ratio_outside_dialogue(text)
    if cjk_ratio < 0.05:
        d1_pts = 12.0
    elif cjk_ratio < 0.15:
        d1_pts = 6.0
        fix_actions.append(f"Translate remaining {cjk_ratio:.0%} non-English prose outside dialogue quotes into English.")
    else:
        d1_pts = 0.0
        _block("AD05", f"compiled video prompt contains {cjk_ratio:.0%} non-English prose outside quoted dialogue (>=15%)")
        fix_actions.append("Rewrite non-English bible anchors / scene-direction prose into English (`## anchor_en` / `## prompt_en`).")
    dims["D1_english_integrity"] = {"score": d1_pts, "max": 12.0, "cjk_ratio": round(cjk_ratio, 3)}

    # D2. Spoken Dialogue Verbatim Fidelity (15 pts)
    req_dids = _required_dialogue_ids(side) if (audio_path in ("native", "hybrid") and not is_previs) else []
    scr_map = scr_dialogue if scr_dialogue is not None else (_load_scr_dialogue_map(project) if project else {})
    missing_dids: list[str] = []
    if req_dids:
        matched = 0
        for did in req_dids:
            line = scr_map.get(did, "")
            if line and line in text:
                matched += 1
            elif not line:
                matched += 1
            else:
                missing_dids.append(did)
        d2_pts = round(13.0 * (matched / len(req_dids)), 2)
        if _SPEECH_LANG_RE.search(text) or re.search(r'\bspeaks?\s*:\s*["{]', text, re.I):
            d2_pts += 2.0
        else:
            fix_actions.append("Frame spoken dialogue with explicit English speaker + language tag (e.g. `Name speaks in Korean: {...}`).")
        if missing_dids:
            _block("PQA03", f"missing verbatim spoken dialogue line(s) in compiled prompt: {', '.join(missing_dids)}")
            fix_actions.append(f"Restore verbatim dialogue text for {', '.join(missing_dids)} from SCR.md.")
    else:
        d2_pts = 15.0
    dims["D2_dialogue_fidelity"] = {"score": d2_pts, "max": 15.0, "required_lines": len(req_dids), "missing": missing_dids}

    # D3. Non-OST Diegetic Sound Default & OST/BGM Exclusion (12 pts)
    if is_previs or is_silent_override:
        d3_pts = 12.0
    else:
        has_diegetic = bool(_DIEGETIC_SOUND_RE.search(text)) or bool(req_dids)
        has_no_bgm = bool(_NO_OST_BGM_RE.search(text))
        d3_pts = (6.0 if has_diegetic else 0.0) + (6.0 if has_no_bgm else 0.0)
        if not has_diegetic:
            _block("PQA05", "missing non-OST diegetic sound layer (ambience/room tone/breathing/foley/SFX)")
            fix_actions.append("Add explicit English diegetic sound layer (ambient room tone, natural breathing, physical foley, synced SFX).")
        if not has_no_bgm:
            _block("PQA05", "missing explicit OST/BGM exclusion (`no OST, no BGM, no background score`)")
            fix_actions.append("Add explicit OST/BGM exclusion (`No OST, no BGM, no background music, no score`).")
    dims["D3_non_ost_audio_default"] = {"score": d3_pts, "max": 12.0}

    # D4. Character Voice Reference Consistency (12 pts)
    spk_chrs = _speaking_chr_ids(side) if (audio_path in ("native", "hybrid") and not is_previs) else []
    disc_v = discovered_voices if discovered_voices is not None else (vdc.discover_character_voice_assets(project) if project else {})
    voc_map = voice_designs if voice_designs is not None else (vdc.load_voice_design_by_chr(project) if project else {})
    side_vrefs = side.get("voice_references") if isinstance(side.get("voice_references"), dict) else {}
    unbound_chrs: list[str] = []
    if spk_chrs:
        score_acc = 0.0
        for cid in spk_chrs:
            has_asset = cid in disc_v
            bound_in_side = cid in side_vrefs and bool((side_vrefs.get(cid) or {}).get("ref"))
            if has_asset:
                if bound_in_side:
                    score_acc += 12.0
                    if not _VOICE_SLOT_RE.search(text):
                        score_acc -= 2.0
                        fix_actions.append(f"Ensure compiled prompt explicitly references bound voice slot/anchor for {cid}.")
                else:
                    unbound_chrs.append(cid)
                    _block("PQA04", f"speaking character {cid} has voice reference asset ({disc_v[cid]['path']}) on disk but is NOT bound in voice_references")
                    fix_actions.append(f"Bind {cid} voice asset ({disc_v[cid]['path']}) into sidecar voice_references and prompt Audio slot.")
            elif cid in voc_map:
                score_acc += 12.0 if _VOICE_SLOT_RE.search(text) else 9.0
                if not _VOICE_SLOT_RE.search(text):
                    fix_actions.append(f"Inject English vocal timbre anchor from VOC spec for {cid}.")
            else:
                score_acc += 12.0
        d4_pts = round(max(0.0, score_acc / len(spk_chrs)), 2)
    else:
        d4_pts = 12.0
    dims["D4_voice_ref_consistency"] = {"score": d4_pts, "max": 12.0, "speaking_chrs": spk_chrs, "unbound_voice_refs": unbound_chrs}

    # D5. Cast Identity, Wardrobe & Zero Internal ID Leak (12 pts)
    vis_chrs = _visible_chr_ids(side)
    labels = side.get("labels") if isinstance(side.get("labels"), dict) else {}
    id_leak = INTERNAL_ID.search(text)
    if id_leak:
        _block("AD08", f"internal ID '{id_leak.group(0)}' leaked into compiled video prompt")
        fix_actions.append(f"Remove internal ID '{id_leak.group(0)}' from prompt prose.")
    present_names = [str(labels.get(cid) or "") for cid in vis_chrs if labels.get(cid)]
    name_hits = sum(1 for nm in present_names if nm.lower() in text.lower())
    name_pts = 7.0 if not present_names else round(7.0 * (name_hits / len(present_names)), 2)
    if present_names and name_hits < len(present_names):
        fix_actions.append("Include every visible character's English display name and wardrobe description in the prompt.")
    inv_pts = 5.0 if (_INVARIANCE_RE.search(text) or not vis_chrs) else 0.0
    if vis_chrs and inv_pts == 0.0:
        fix_actions.append("Add explicit cast invariance lock (`same face, age, outfit, hair; no face drift`).")
    d5_pts = 0.0 if id_leak else round(name_pts + inv_pts, 2)
    dims["D5_cast_identity_wardrobe"] = {"score": d5_pts, "max": 12.0, "id_leak": id_leak.group(0) if id_leak else None}

    # D6. Spatial Setting, Lighting & 180-Degree Axis (8 pts)
    has_axis_light = bool(_AXIS_LIGHT_RE.search(text))
    d6_pts = 8.0 if has_axis_light else 3.0
    if not has_axis_light:
        fix_actions.append("Specify location lighting direction/palette and 180-degree screen-left/right axis continuity.")
    dims["D6_spatial_axis_lighting"] = {"score": d6_pts, "max": 8.0}

    # D7. Action, Camera & Beat Choreography (10 pts)
    has_action_cam = bool(_ACTION_CAM_RE.search(text)) and len(text.strip()) >= 80
    has_buzz = bool(_VAGUE_BUZZ_RE.search(text))
    d7_pts = (10.0 if has_action_cam else 4.0) - (3.0 if has_buzz else 0.0)
    d7_pts = max(0.0, d7_pts)
    if not has_action_cam:
        fix_actions.append("Add concrete camera framing/motion and observable physical action beats.")
    if has_buzz:
        fix_actions.append("Remove vague buzzwords (epic/masterpiece/8k); replace with concrete lens and action verbs.")
    dims["D7_action_camera_choreography"] = {"score": d7_pts, "max": 10.0}

    # D8. Acting, FACS & Restraint Fidelity (8 pts)
    if req_dids or side.get("acting_sub_beats") or side.get("facs_acting"):
        has_acting = bool(_ACTING_RE.search(text))
        d8_pts = 8.0 if has_acting else 3.0
        if not has_acting:
            fix_actions.append("Add grounded facial micro-expression/gaze/breathing cues or FACS AU acting direction.")
    else:
        d8_pts = 8.0
    dims["D8_acting_facs_restraint"] = {"score": d8_pts, "max": 8.0}

    # D9. Clean-Frame & Reference-Grid Guards (6 pts)
    has_clean = bool(_CLEAN_FRAME_RE.search(text))
    has_refs = bool(side.get("references"))
    has_grid = (not has_refs) or bool(_GRID_GUARD_RE.search(text))
    d9_pts = (4.0 if has_clean else 0.0) + (2.0 if has_grid else 0.0)
    if not has_clean:
        fix_actions.append("Add clean-frame negative guard (`No subtitles, no captions, no readable text, no watermarks, no logos`).")
    if has_refs and not has_grid:
        fix_actions.append("Add reference-grid exclusion (`no character sheet grid, no split-screen, no multiple poses`).")
    dims["D9_clean_frame_guards"] = {"score": d9_pts, "max": 6.0}

    # D10. Model-Fit Budget & End-State Continuity (5 pts)
    fit = mfit.resolve_fit(side.get("target_model"), host=side.get("target_host") or side.get("host"))
    max_chars = int(fit.get("max_prompt_chars") or 5000)
    within_budget = len(text) <= max_chars
    has_cont = bool(_CONTINUITY_RE.search(text))
    d10_pts = (3.0 if within_budget else 0.0) + (2.0 if has_cont else 1.0)
    if not within_budget:
        _block("PQA03", f"compiled prompt length ({len(text)}) exceeds target model max_prompt_chars ({max_chars})")
        fix_actions.append(f"Compress prompt below {max_chars} chars without losing dialogue or audio/negative locks.")
    dims["D10_model_fit_continuity"] = {"score": d10_pts, "max": 5.0, "chars": len(text), "max_chars": max_chars}

    # DES-106 Pre-Flight Hygiene check: deduct/block PF07 quality spam & flag PF04 pronoun bleeding
    try:
        import prompt_preflight_linter as _pfl_qa  # noqa: PLC0415

        vis_n = max(1, len(vis_chrs))
        pf_res = _pfl_qa.lint_prompt(text, mode="r2v", char_count=vis_n, duration_s=5.0)
        pf07_hits = [f for f in pf_res["findings"] if f["code"] == "PF07"]
        if pf07_hits:
            _block("PF07", pf07_hits[0]["message"])
            fix_actions.append(pf07_hits[0].get("suggested_fix") or "Remove obsolete quality spam tags (8k/masterpiece/hyperrealistic).")
        dims["D11_preflight_hygiene"] = {"score": 0.0, "max": 0.0, "preflight_findings": pf_res["findings"]}
    except Exception:
        pass

    total_score = round(sum(float(d["score"]) for d in dims.values()), 2)
    return {
        "fidelity_score": total_score,
        "dimensions": dims,
        "hard_blockers": hard_blockers,
        "fix_actions": list(dict.fromkeys(fix_actions)),
        "prompt_sha256": _sha256_text(text),
    }


def _apply_deterministic_refinements(
    prompt_text: str,
    side: dict[str, Any],
    evaluation: dict[str, Any],
    *,
    discovered_voices: dict[str, dict[str, Any]],
    voice_designs: dict[str, dict[str, Any]],
) -> tuple[str, dict[str, Any], list[str]]:
    """Apply deterministic, truthful English fixes for structural gaps (never invents dialogue)."""
    updated_text = prompt_text.rstrip()
    updated_side = dict(side)
    applied: list[str] = []

    # 0. DES-106: deterministically strip PF07 quality spam tags if present
    try:
        import prompt_preflight_linter as _pfl_ref  # noqa: PLC0415

        cleaned = _pfl_ref.sanitize_prompt(updated_text)
        if cleaned != updated_text:
            updated_text = cleaned
            applied.append("stripped obsolete quality spam tags (PF07)")
    except Exception:
        pass

    # 1. Bind any unbound discovered character voice reference assets into sidecar + prompt
    unbound = list((evaluation["dimensions"].get("D4_voice_ref_consistency") or {}).get("unbound_voice_refs") or [])
    if unbound:
        vrefs = dict(updated_side.get("voice_references") or {})
        used_slots = {int(v.get("slot_index") or 0) for v in vrefs.values() if isinstance(v, dict)}
        next_slot = max(used_slots, default=0) + 1
        labels = updated_side.get("labels") if isinstance(updated_side.get("labels"), dict) else {}
        slot_additions: list[str] = []
        for cid in unbound:
            if cid not in discovered_voices:
                continue
            vm = discovered_voices[cid]
            vrefs[cid] = {
                "ref": f"{vm['ref_id']}@v1",
                "kind": vm["kind"],
                "label": f"{labels.get(cid) or cid} voice",
                "slot_index": next_slot,
                "imports": ["audio_voice", "emotion", "tempo"],
                "excludes": ["bgm", "background"],
                "path": vm["path"],
                "sha256": vm["sha256"],
            }
            slot_additions.append(
                f"Audio {next_slot} ({labels.get(cid) or 'character'} voice): use only for audio_voice, emotion, tempo; do not copy bgm or background."
            )
            next_slot += 1
        updated_side["voice_references"] = vrefs
        if slot_additions:
            updated_text = updated_text + "\n\n" + "\n".join(slot_additions)
            applied.append(f"bound voice_references for {', '.join(unbound)}")

    # 2. Inject VOC English vocal anchor when character has voice-design spec and prompt lacks vocal cues
    spk_chrs = list((evaluation["dimensions"].get("D4_voice_ref_consistency") or {}).get("speaking_chrs") or [])
    if spk_chrs and not _VOICE_SLOT_RE.search(updated_text):
        anchors = []
        for cid in spk_chrs:
            if cid in voice_designs:
                nv = vdc.compile_for_native_video(voice_designs[cid])
                if nv.get("anchor_en"):
                    anchors.append(nv["anchor_en"])
        if anchors:
            updated_text += "\n\nVoice consistency lock: " + "; ".join(anchors) + "."
            applied.append("added VOC native vocal timbre anchor")

    # 3. Non-OST diegetic sound default & OST/BGM exclusion
    d3 = evaluation["dimensions"].get("D3_non_ost_audio_default") or {}
    if float(d3.get("score", 12)) < 12.0:
        if not _DIEGETIC_SOUND_RE.search(updated_text):
            updated_text += "\n\nSound: natural ambient room tone, subtle character breathing, and exact physical contact foley synced to on-screen motion."
            applied.append("added non-OST diegetic ambience/breathing/foley sound layer")
        if not _NO_OST_BGM_RE.search(updated_text):
            updated_text += "\n\nNo OST, no BGM, no background music, no score, no soundtrack."
            applied.append("added explicit OST/BGM exclusion")

    # 4. Cast invariance lock
    d5 = evaluation["dimensions"].get("D5_cast_identity_wardrobe") or {}
    if float(d5.get("score", 12)) < 12.0 and not _INVARIANCE_RE.search(updated_text) and _visible_chr_ids(updated_side):
        updated_text += "\n\nMaintain the same face, age, outfit, and hair across every frame with no face drift."
        applied.append("added cast invariance lock")

    # 5. Spatial 180-degree axis & lighting continuity
    if float((evaluation["dimensions"].get("D6_spatial_axis_lighting") or {}).get("score", 8)) < 8.0:
        updated_text += "\n\nMaintain the 180-degree axis, screen-left/right eyeline continuity, and consistent directional lighting."
        applied.append("added 180-degree axis and lighting lock")

    # 6. Acting/micro-expression cue on dialogue clips
    if float((evaluation["dimensions"].get("D8_acting_facs_restraint") or {}).get("score", 8)) < 8.0:
        updated_text += "\n\nGrounded cinema micro-expressions driven by gaze, breath, and jaw tension; no theatrical stage overacting."
        applied.append("added grounded acting restraint cue")

    # 7. Clean-frame & reference-grid guards
    if float((evaluation["dimensions"].get("D9_clean_frame_guards") or {}).get("score", 6)) < 6.0:
        if not _CLEAN_FRAME_RE.search(updated_text):
            updated_text += "\n\nNo subtitles, no captions, no readable text, no watermarks, no logos."
            applied.append("added clean-frame text/watermark guard")
        if updated_side.get("references") and not _GRID_GUARD_RE.search(updated_text):
            updated_text += " Do not render character sheet grids, split-screen panels, or multiple poses."
            applied.append("added reference sheet grid guard")

    # 8. End-state continuity cue
    if not _CONTINUITY_RE.search(updated_text):
        updated_text += "\n\nHold final posture cleanly for seamless continuity into the next clip."
        applied.append("added end-state continuity cue")

    return updated_text + "\n", updated_side, applied


def evaluate_project(
    project: Path,
    *,
    min_score: float = DEFAULT_MIN_SCORE,
    write: bool = False,
    qa_round: int = 1,
    refinement_log: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run mandatory scene fidelity QA across all compiled prompts in 06_prompt/."""
    root = project.resolve()
    packets = discover_compiled_packets(root)
    scr_map = _load_scr_dialogue_map(root)
    disc_v = vdc.discover_character_voice_assets(root)
    voc_map = vdc.load_voice_design_by_chr(root)

    results: list[dict[str, Any]] = []
    for pkt in packets:
        text = pkt["prompt_path"].read_text(encoding="utf-8")
        ev = score_prompt_fidelity(
            text,
            pkt["side"],
            project=root,
            scr_dialogue=scr_map,
            discovered_voices=disc_v,
            voice_designs=voc_map,
        )
        passed = (ev["fidelity_score"] >= min_score) and (not ev["hard_blockers"])
        results.append({
            "packet_id": pkt["packet_id"],
            "gen": pkt["gen"],
            "prompt_path": pkt["prompt_path"].relative_to(root).as_posix(),
            "map_path": pkt["map_path"].relative_to(root).as_posix(),
            "prompt_sha256": ev["prompt_sha256"],
            "fidelity_score": ev["fidelity_score"],
            "min_score": min_score,
            "passed": passed,
            "hard_blockers": ev["hard_blockers"],
            "fix_actions": ev["fix_actions"],
            "dimensions": ev["dimensions"],
        })

    all_passed = bool(results) and all(r["passed"] for r in results)
    min_observed = min((r["fidelity_score"] for r in results), default=0.0)
    avg_observed = round(sum(r["fidelity_score"] for r in results) / len(results), 2) if results else 0.0

    report: dict[str, Any] = {
        "format": "prompt-qa-report/1",
        "min_score": min_score,
        "qa_round": qa_round,
        "qa_completed_at": datetime.now(timezone.utc).isoformat(),
        "packet_count": len(results),
        "passed_count": sum(1 for r in results if r["passed"]),
        "min_fidelity_score": min_observed,
        "avg_fidelity_score": avg_observed,
        "all_passed": all_passed,
        "packets": results,
        "refinement_history": refinement_log or [],
    }
    if write:
        dest = root / REPORT_REL
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report["written_path"] = str(dest)
    return report


def refine_project_until_pass(
    project: Path,
    *,
    min_score: float = DEFAULT_MIN_SCORE,
    max_rounds: int = 3,
) -> dict[str, Any]:
    """Execute mandatory QA -> deterministic revise -> re-QA loop until all prompts reach >= min_score (or max_rounds)."""
    root = project.resolve()
    history: list[dict[str, Any]] = []
    report = evaluate_project(root, min_score=min_score, write=True, qa_round=1, refinement_log=history)
    if report["all_passed"] or report["packet_count"] == 0:
        return report

    disc_v = vdc.discover_character_voice_assets(root)
    voc_map = vdc.load_voice_design_by_chr(root)

    for rnd in range(2, max_rounds + 1):
        changed_any = False
        round_changes: list[dict[str, Any]] = []
        for pkt_res in report["packets"]:
            if pkt_res["passed"]:
                continue
            p_path = root / pkt_res["prompt_path"]
            m_path = root / pkt_res["map_path"]
            cur_text = p_path.read_text(encoding="utf-8")
            cur_side = _read_json(m_path)
            new_text, new_side, applied = _apply_deterministic_refinements(
                cur_text,
                cur_side,
                pkt_res,
                discovered_voices=disc_v,
                voice_designs=voc_map,
            )
            if applied:
                p_path.write_text(new_text, encoding="utf-8")
                m_path.write_text(json.dumps(new_side, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                changed_any = True
                round_changes.append({"packet_id": pkt_res["packet_id"], "applied": applied})
        history.append({"round": rnd, "changes": round_changes})
        report = evaluate_project(root, min_score=min_score, write=True, qa_round=rnd, refinement_log=history)
        if report["all_passed"] or not changed_any:
            break
    return report


def verify_gate(project: Path, *, min_score: float = DEFAULT_MIN_SCORE) -> dict[str, Any]:
    """Hard gate invoked before production entry (`project_pre_to_pro.py` & `production/bindings.py`).

    Blocks production if compiled prompts exist under `06_prompt/` and:
      - `PQA01`: `06_prompt/prompt-qa-report-v1.json` does not exist (mandatory QA skipped)
      - `PQA02`: any compiled prompt changed after QA (SHA-256 mismatch)
      - `PQA03`: any packet scored < min_score (default 95.0%) or has hard blockers
      - `PQA04`: speaking character has unbound voice reference asset
      - `PQA05`: non-OST sound default or OST/BGM exclusion missing
    """
    root = project.resolve()
    packets = discover_compiled_packets(root)
    if not packets:
        return {"ok": True, "required": False, "packet_count": 0, "blockers": []}

    report_path = root / REPORT_REL
    if not report_path.is_file():
        return {
            "ok": False,
            "required": True,
            "packet_count": len(packets),
            "blockers": [{
                "code": "PQA01",
                "severity": "error",
                "target": REPORT_REL,
                "message": (
                    "Mandatory preproduction prompt QA has not been run (`06_prompt/prompt-qa-report-v1.json` missing). "
                    "Run `python3 video-preproduction-skills/scripts/prompt_fidelity_qa.py qa-loop --project <ROOT> --min-score 95 --json` first."
                ),
            }],
        }

    report = _read_json(report_path)
    by_id = {str(p.get("packet_id")): p for p in (report.get("packets") or []) if isinstance(p, dict)}
    blockers: list[dict[str, str]] = []
    for pkt in packets:
        pid = pkt["packet_id"]
        rec = by_id.get(pid)
        if rec is None:
            blockers.append({
                "code": "PQA01",
                "severity": "error",
                "target": pid,
                "message": f"{pid} is missing from {REPORT_REL}; re-run mandatory prompt QA",
            })
            continue
        cur_sha = _sha256_text(pkt["prompt_path"].read_text(encoding="utf-8"))
        if cur_sha != rec.get("prompt_sha256"):
            blockers.append({
                "code": "PQA02",
                "severity": "error",
                "target": pid,
                "message": f"{pid} prompt modified after QA (SHA mismatch); re-run prompt_fidelity_qa.py until >= {min_score:.0f}%",
            })
            continue
        score = float(rec.get("fidelity_score") or 0.0)
        for hb in rec.get("hard_blockers") or []:
            if isinstance(hb, dict):
                blockers.append({
                    "code": str(hb.get("code") or "PQA03"),
                    "severity": "error",
                    "target": pid,
                    "message": str(hb.get("message") or "hard blocker"),
                })
        if score < min_score:
            blockers.append({
                "code": "PQA03",
                "severity": "error",
                "target": pid,
                "message": f"{pid} scene reproduction fidelity {score:.1f}% < {min_score:.0f}% threshold; revise prompt and re-QA before production",
            })

    return {
        "ok": not blockers,
        "required": True,
        "packet_count": len(packets),
        "min_score": min_score,
        "min_fidelity_score": report.get("min_fidelity_score"),
        "avg_fidelity_score": report.get("avg_fidelity_score"),
        "qa_round": report.get("qa_round"),
        "blockers": blockers,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("check", help="Run 1 pass of scene fidelity QA across 06_prompt/")
    pc.add_argument("--project", type=Path, required=True)
    pc.add_argument("--min-score", type=float, default=DEFAULT_MIN_SCORE)
    pc.add_argument("--write", action="store_true")
    pc.add_argument("--json", action="store_true", dest="as_json")

    pl = sub.add_parser("qa-loop", help="Run mandatory QA -> deterministic revise -> re-QA loop until >= min-score")
    pl.add_argument("--project", type=Path, required=True)
    pl.add_argument("--min-score", type=float, default=DEFAULT_MIN_SCORE)
    pl.add_argument("--max-rounds", type=int, default=3)
    pl.add_argument("--json", action="store_true", dest="as_json")

    pv = sub.add_parser("verify", help="Verify fresh >=95%% QA pass gate before production entry")
    pv.add_argument("--project", type=Path, required=True)
    pv.add_argument("--min-score", type=float, default=DEFAULT_MIN_SCORE)
    pv.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    if args.cmd == "check":
        res = evaluate_project(args.project, min_score=args.min_score, write=args.write)
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"prompt-fidelity-qa: passed={res['passed_count']}/{res['packet_count']} min={res['min_fidelity_score']}% ok={res['all_passed']}")
        return 0 if res["all_passed"] else 1
    if args.cmd == "qa-loop":
        res = refine_project_until_pass(args.project, min_score=args.min_score, max_rounds=args.max_rounds)
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"prompt-fidelity-qa-loop: round={res['qa_round']} passed={res['passed_count']}/{res['packet_count']} min={res['min_fidelity_score']}% ok={res['all_passed']}")
        return 0 if res["all_passed"] else 1
    res = verify_gate(args.project, min_score=args.min_score)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.as_json else f"prompt-fidelity-gate: ok={res['ok']} blockers={len(res['blockers'])}")
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
