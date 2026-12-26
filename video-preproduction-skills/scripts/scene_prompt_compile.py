#!/usr/bin/env python3
"""씬 프롬프트 컴파일러 (references/scene-prompt-formula.md, DES-93).

보드·대본·바이블(SSOT)과 `06_prompt/scene-direction.json`(컷별 연출)으로 모델별 제출 프롬프트를 만든다.
모델 카드 → 클립 나누기 → 참조 고르기 → 방식별 작성 → 검사. 차단 사유가 하나라도 있으면 아무 파일도 쓰지 않는다.

  scene_prompt_compile.py --project <ROOT> [--model ID] [--host newtake] [--json]

scene-direction.json:
  {"model": "seedance_2_6_flash", "host": "newtake",       # 모델 id/별칭: model_cards.py list
   "models": {"GEN-05": "happy_wan"},                      # GEN별 모델(선택)
   "resolution": "720p", "aspect": "16:9",                 # 선택, 카드 제원 검사
   "cuts": {"S01-C01": {"camera": "", "action": "", "performance": "", "sfx": ""}},
   "gens": {"GEN-01": {"handoff": "", "space": "", "end": "", "ban": "", "notes": []}},
   "no_lipsync": ["CHR-15"],                               # 입이 없는 화자(선택)
   "extra_cast": {"S01-C01": ["CHR-02", "WRD-01b"]}}       # 보드에 안 적혔지만 화면에 있는 것(선택)
GEN 묶음은 보드 `gen` 열(모델 길이를 넘으면 01a, 01b…로 나눔), 참조는 `05_sheet/REF/REF-<ID>-*`와 `05_sheet/IMG/<panel>.png`.
"""
from __future__ import annotations

import argparse
import csv
import json
import hashlib
import math
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import model_cards as mc  # noqa: E402
import model_bindings as mb  # noqa: E402
import host_capabilities as hc  # noqa: E402
from scene_generation_units import partition_units  # noqa: E402
from scene_reference_ir import IMAGE_EXTS, build_previs_reference_ir, build_reference_ir  # noqa: E402
from scene_qa_vpr import render_qa_vpr  # noqa: E402
from scene_production_emit import artifact_model_name, build_batch, build_refplan, build_sidecar, write_fixed_baseline  # noqa: E402
from scene_previs_prompt import render_edit_prompt  # noqa: E402

SHORT_CUT_S = 1.0  # 이보다 짧은 컷은 앞 SHOT에 묶는다 (VPC01)
FIELDS = (("camera", "Camera"), ("action", "Action"), ("performance", "Performance"), ("sfx", "SFX"))
CAMERA_MOVES = r"push[- ]?in|pull(?: back)?|track|orbit|pan\b|tilt|crane|zoom|whip|dolly"
VAGUE = r"\b(epic|insane|8k|masterpiece|best quality|dynamic)\b|역동적|멋지게|화려하게"


def _ids(value: str | None) -> list[str]:
    return [x.split("@")[0].strip() for x in (value or "").split(";") if re.match(r"\s*(CHR|WRD|LOC|PRP)-", x)]


def _section(path: Path, heading: str) -> str:
    if not path.is_file():
        return ""
    m = re.search(rf"(?ms)^## {heading}\s*\n(.*?)(?=^## |\Z)", path.read_text(encoding="utf-8"))
    return " ".join(m.group(1).split()) if m else ""


def _title(path: Path, fallback: str) -> str:
    if not path.is_file():
        return fallback
    m = re.search(r"(?m)^#\s+\S+\s*[—-]\s*([^(\n]+)", path.read_text(encoding="utf-8"))
    return m.group(1).strip() if m else fallback


def _en_display_name(path: Path, fallback: str) -> str:
    """Prefer English parenthetical name in bible heading (e.g. `# CHR-01 — 서연 (Seoyeon)` -> `Seoyeon`)."""
    if not path.is_file():
        return fallback
    first = (path.read_text(encoding="utf-8", errors="ignore").splitlines() or [""])[0]
    m_en = re.search(r"\(([A-Za-z][A-Za-z0-9 _\-']{1,40})\)", first)
    if m_en:
        return m_en.group(1).strip()
    return _title(path, fallback)


def _ref(root: Path, ident: str) -> str | None:
    hits = sorted((root / "05_sheet/REF").glob(f"REF-{ident}[-.]*"))
    images = [path for path in hits if path.suffix.lower() in IMAGE_EXTS]
    return str(images[0].relative_to(root)) if images else None


def _screenplay(root: Path) -> tuple[dict, dict, list[str]]:
    text = (root / "01_story/SCR.md").read_text(encoding="utf-8")
    block = re.search(r"```speech-timing\n(.*?)```", text, re.S)
    timing = {x["ids"][0]: x for x in json.loads(block.group(1))} if block else {}
    meta = {}
    for m in re.finditer(r"(?m)^\s*-?\s*(D\d{3}):.*\n\s+meta:\s*(.*)$", text):
        parts = [p.strip() for p in m.group(2).split("|")] + ["", "", ""]
        meta[m.group(1)] = parts[:3]
    return timing, meta, ([] if block or not meta else ["SCR.md: speech-timing block missing"])


def _lines(row: dict) -> dict:
    return json.loads(row["dialogue_text"]) if (row.get("dialogue_text") or "").strip() else {}


def _post_owned_dialogue(rows: list[dict]) -> set[str]:
    """Dialogue shared by normal and previs units belongs to post, not generation audio."""
    owners: dict[str, set[str]] = {}
    for row in rows:
        kind = "previs" if (row.get("render_mode") or "").strip() == "previs_v2v" else "normal"
        for did in _lines(row):
            owners.setdefault(did, set()).add(kind)
    return {did for did, kinds in owners.items() if kinds == {"normal", "previs"}}


# --- 1. 클립 나누기 -------------------------------------------------------

def split_clips(cuts: list[dict], duration: dict) -> tuple[list[list[dict]], list[str]]:
    """모델 최대 길이에 맞춰 컷 경계에서 나눈다. 같은 대사가 걸친 컷은 떼지 않는다."""
    blocks: list[list[dict]] = []
    for row in cuts:
        if blocks and set(_lines(row)) & set(_lines(blocks[-1][-1])):
            blocks[-1].append(row)
        else:
            blocks.append([row])
    limit = duration.get("max")
    if not limit:
        return [cuts], []
    span = lambda rows: float(rows[-1]["t_end"]) - float(rows[0]["t_start"])
    clips, errors = [], []
    for block in blocks:
        if span(block) > limit + 0.01:
            errors.append(f"{block[0]['cut']}: {span(block):.1f}s is longer than the model maximum {limit}s")
        if clips and span(clips[-1] + block) <= limit + 0.01:
            clips[-1] += block
        else:
            clips.append(list(block))
    return clips, errors


def request_duration(span: float, duration: dict) -> int:
    need = max(math.ceil(span - 0.01), 1)
    if duration.get("options"):
        return next((o for o in duration["options"] if o >= need), duration["options"][-1])
    return max(need, int(duration.get("min") or 1))


# --- 2. 참조 고르기 -------------------------------------------------------

def select_refs(root: Path, cuts: list[dict], cast, wardrobes, locs, props, spec: dict, name):
    """(참조 목록, 경고, 오류). 우선순위: 인물 → 의상 → 장소 → 소품 → 패널(긴 컷의 P1 먼저)."""
    wanted, errors, warnings = [], [], []
    groups = (
        (cast, " — use only for face, design, proportions, and material; ignore sheet background, grid, and pose"),
        (wardrobes, " — use only for wardrobe; ignore pose and background"),
        (locs, " — use only for spatial architecture, lighting, and palette; ignore people and text inside"),
        (props, " — use only for prop shape and material"),
    )
    for idents, role_text in groups:
        for ident in idents:
            path = _ref(root, ident)
            if path:
                wanted.append({"path": path, "id": ident, "text": f"{name(ident)}{role_text}"})
            elif ident.startswith(("CHR", "LOC")):
                errors.append(f"reference image missing for {ident}")
    panels = [(r["cut"], p.strip()) for r in cuts for p in (r.get("panels") or "").split(";") if p.strip()]
    frames = []
    for cut_id, panel in panels:
        path = f"05_sheet/IMG/{panel}.png"
        if not (root / path).is_file():
            errors.append(f"panel image missing {path}")
            continue
        frames.append({"path": path, "id": panel, "cut": cut_id,
                       "text": f"{cut_id} keyframe: reference composition, placement, and lighting only; do not freeze in this pose"})
    roles = spec.get("roles", {})
    if "image_references" not in roles:
        if "start_image" in roles and frames:
            warnings += [f"{w['id']}: 이 모델은 참조 이미지를 받지 않아 글로만 지시" for w in wanted]
            return [{**frames[0], "role": "start_image", "text": "First frame. Start from this composition"}], warnings, errors
        warnings.append("이 모델은 이미지 입력이 없어 모든 참조를 글로만 지시")
        return [], warnings, errors
    cap = roles["image_references"].get("max") or spec.get("image_total")
    if spec.get("image_total") and cap:
        cap = min(cap, spec["image_total"])
    if not cap:
        cap = 4
        warnings.append("참조 장수 제원이 없어 4장으로 제한")
    chosen = wanted[:cap]
    for item in wanted[cap:]:
        if item["id"].startswith("CHR"):
            errors.append(f"{item['id']}: 참조 한도 {cap}장에 인물이 다 들어가지 않음")
        else:
            warnings.append(f"{item['id']}: 참조 한도 {cap}장 초과로 제외")
    length = {r["cut"]: float(r["t_end"]) - float(r["t_start"]) for r in cuts}
    first = sorted((f for f in frames if f["id"].endswith("-P1")), key=lambda f: -length[f["cut"]])
    picked = (first + [f for f in frames if f not in first])[: max(0, cap - len(chosen))]
    dropped = len(frames) - len(picked)
    if dropped:
        warnings.append(f"키프레임 {dropped}장은 참조 한도로 제외")
    chosen += [f for f in frames if f in picked]
    return [{**c, "role": "image_references"} for c in chosen], warnings, errors


# --- 3. 방식별 작성기 ------------------------------------------------------

def tag_for(writer: dict, index: int) -> str:
    style = writer.get("tag")
    if not style:
        return f"reference image {index}"
    n = index - 1 + writer.get("tag_base", 1)
    return style.format(Type="Image", type="image", TYPE="IMAGE", n=n)


def shot_header(writer: dict, i: int, shot: dict) -> str:
    ids = ", ".join(shot["ids"])
    kind = writer.get("header", "timed")
    if kind == "untimed":
        return f"Shot {i} | {ids}"
    if kind == "clock":
        stamp = lambda s: f"{int(s) // 60:02d}:{s % 60:04.1f}"
        return f"[{stamp(shot['a'])}-{stamp(shot['b'])}] SHOT {i} | {ids}"
    return f"SHOT {i} | {shot['a']:.1f}–{shot['b']:.1f}s | {ids}"


def line_text(writer: dict, did: str, tm: dict, t0: float, speaker: str, speed: str, tone: str, where: str, lang: str) -> str:
    timing = "" if writer.get("header") == "untimed" else f" [{tm['start'] - t0:.1f}–{tm['end'] - t0:.1f}s]"
    lang_en = {"한국어": "Korean", "영어": "English", "일본어": "Japanese", "중국어": "Chinese"}.get(lang, lang or "Korean")
    return (
        f"Dialogue {did}{timing} {speaker} ({speed}, {tone}, {where}, speaks in {lang_en}): "
        + writer["dialogue"].replace("{line}", tm["text"]).replace("{{", "{").replace("}}", "}")
    )


def _wrap(template: str, value: str) -> str:
    return template.replace("{text}", value).replace("{{", "{").replace("}}", "}")


def render(card: dict, family: dict, clip: dict) -> str:
    writer = family["writer"]
    number = {r["id"]: i for i, r in enumerate(clip["refs"], 1)}
    ref_lines = [f"{tag_for(writer, i)}: {r['text']}." for i, r in enumerate(clip["refs"], 1)]
    shots = []
    for i, shot in enumerate(clip["shots"], 1):
        body = []
        for part in shot["parts"]:
            if part["lead"]:
                body.append(part["lead"])
            for key, label in FIELDS:
                value = part["direction"].get(key, "")
                if value or not clip.get("frame_refinement_note"):
                    body.append(f"{label}: {_wrap(writer['sfx'], value) if key == 'sfx' else value}")
            if part["direction"].get("frame_refinement_note"):
                body.append(f"Frame refinement: {part['direction']['frame_refinement_note']}")
            body += part["dialogue"]
            keys = " ".join(f"({tag_for(writer, number[p])})" for p in part["panels"] if p in number)
            if keys:
                body.append(f"Composition reference {keys}")
        shots.append(shot_header(writer, i, shot) + "\n" + "\n".join(body))
    lock = []
    for ident, label, desc in clip["cast"]:
        lock.append(f"- {label}" + (f" ({tag_for(writer, number[ident])})" if ident in number else "") + f": {desc}")
    lock += clip["locks"]
    blocks = [("FORMAT", f"{clip['duration_s']}s, {clip['aspect']}, 24fps, {clip['look']}. Connect {len(clip['shots'])} SHOT(s) with hard cuts (no internal cut within a SHOT)."),
              ("CONTINUITY IN", clip["handoff"])]
    if ref_lines:
        blocks.append(("REFERENCE ROLES", "\n".join(ref_lines + ["Do not render character sheet grids, multiple poses, or text labels on screen."])))
    blocks += [("CAST LOCK", "Only the listed subjects appear; no duplicate or extra characters.\n" + "\n".join(lock)),
               ("SPACE & LIGHT", clip["space"])]
    if clip.get("frame_refinement_note"):
        frn = clip["frame_refinement_note"]
        if isinstance(frn, list):
            frn_text = "\n".join(f"- {item}" for item in frn if str(item).strip())
        elif isinstance(frn, dict):
            frn_text = "\n".join(f"- {k}: {v}" for k, v in frn.items() if str(v).strip())
        else:
            frn_text = str(frn).strip()
        if frn_text:
            blocks.append(("FRAME REFINEMENT", frn_text))
    from cp2 import cinematic_acting as _ca  # noqa: PLC0415
    _acting_rendered = _ca.compile_acting_blocks(clip, is_ko=False)
    if _acting_rendered["active"]:
        act_lines = [
            x for x in (_acting_rendered["b2_clause"], _acting_rendered["b5_clause"], _acting_rendered["b6_clause"]) if x
        ]
        if act_lines:
            blocks.append(("ACTING & VOCAL", "\n".join(act_lines)))
    blocks += [("SHOTS", "\n\n".join(shots)),
               ("END FRAME", clip["end"]),
               ("AUDIO", "Include all diegetic sound (synchronized dialogue, natural breathing, ambient room tone, physical foley, and exact-frame SFX); strictly exclude OST and BGM. " + ("Speak only the quoted/braced dialogue lines. " if clip["has_line"] else "No dialogue and no narration. ") + "No OST, no BGM, no background music, no score, no soundtrack."),
               ("DO NOT", f"{clip['ban']}. No OST, no BGM, no background score, no subtitles, no captions, no readable text, no logos, no watermarks, no face drift, no deformed hands, no split-screen reference grid.")]
    return "\n\n".join(f"[{title}]\n{body}" for title, body in blocks) + "\n"


# --- 4. 검사 -------------------------------------------------------------

def check_rules(card: dict, family: dict, clip: dict, prompt: str) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    lines = {k: v for s in clip["shots"] for k, v in s["lines"].items()}
    directions = [p["direction"] for s in clip["shots"] for p in s["parts"]]
    for rule in family.get("rules") or []:
        check, value, hit = rule["check"], rule.get("value"), ""
        if check == "max_chars" and len(prompt) > value:
            hit = f"prompt {len(prompt)} chars > {value}"
        elif check == "languages" and lines and "ko" not in value:
            hit = f"languages: 지원 언어 {value}, 대사는 한국어"
        elif check == "max_shots" and len(clip["shots"]) > value:
            hit = f"SHOT {len(clip['shots'])}개 > {value}"
        elif check == "max_subjects" and len(clip["cast"]) > value:
            hit = f"인물·개체 {len(clip['cast'])} > {value}"
        elif check == "long_multishot" and len(clip["shots"]) > 1 and clip["duration_s"] > value:
            hit = f"{clip['duration_s']}s 멀티샷 > {value}s"
        elif check == "action_heavy" and any(re.search(r"타격|충돌|도약|돌진|punch|fight", d.get("action", "")) for d in directions):
            hit = "액션 컷: 이 모델은 액션에 약하다는 보고"
        elif check == "non_english_dialogue" and lines:
            hit = "영어가 아닌 대사"
        elif check == "dialogue_budget" and lines:
            words = sum(len(v.split()) for v in lines.values())
            budget = 10 if clip["duration_s"] <= 10 else 16 if clip["duration_s"] <= 15 else 40
            if words > budget:
                hit = f"대사 {words}어절 > {budget}"
        elif check == "one_camera_move":
            many = [d.get("camera", "") for d in directions if len(re.findall(CAMERA_MOVES, d.get("camera", ""), re.I)) > 1]
            if many:
                hit = f"카메라 무빙 2개 이상: {many[0]}"
        elif check == "vague_words":
            found = [d for d in directions if re.search(VAGUE, f"{d.get('camera', '')} {d.get('action', '')}", re.I)]
            if found:
                hit = "모호한 형용 표현"
        if hit:
            (errors if rule["level"] == "block" else warnings).append(f"{hit} [{rule['id']}, {rule['evidence']}]")
    # AD05: guard compiled scene prompt prose against non-English leakage outside quoted/braced dialogue
    from cp2 import acting_density_lint as _adl_spc  # noqa: PLC0415
    _cjk_ratio = _adl_spc._cjk_ratio_outside_dialogue(prompt)
    if _cjk_ratio >= 0.15:
        _msg = f"AD05: compiled scene prompt has {_cjk_ratio:.0%} non-English prose outside quoted dialogue; provide ## anchor_en / English scene-direction"
        (errors if clip.get("strict_english") else warnings).append(_msg)
    return errors, warnings


def verify_sync(clips: list[dict], cut_ids: list[str], timing: dict, generation_exempt: set[str] | None = None) -> list[str]:
    """모든 컷이 정확히 1개 SHOT에, 모든 대사가 1회 원문 그대로 클립 안에 있는가."""
    errors, seen, said = [], [], {}
    generation_exempt = generation_exempt or set()
    for clip in clips:
        for shot in clip["shots"]:
            seen += shot["cuts"]
            for did, text in shot["lines"].items():
                said.setdefault(did, []).append(clip["id"])
                if text != (timing.get(did) or {}).get("text") or text not in clip["text"]:
                    errors.append(f"{did}: text does not match SCR.md speech-timing")
    for cid in cut_ids:
        if seen.count(cid) != 1:
            errors.append(f"{cid}: appears {seen.count(cid)} times in prompts")
    for did in timing:
        expected = 0 if did in generation_exempt else 1
        if len(said.get(did, [])) != expected:
            errors.append(f"{did}: spoken {len(said.get(did, []))} times, expected {expected}")
    return errors


def _second_text(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{float(value):.1f}"


def _clean_sentence(text: Any) -> str:
    return " ".join(str(text or "").split()).strip().rstrip(".")


def _previs_dialogue_meta(root: Path, row: dict, visible: list[str], cast: list[str], name, duration: float) -> tuple[dict[str, dict], list[str]]:
    """Build sidecar speech metadata without asking the edit model to synthesize audio."""
    timing, script_meta, screen_errors = _screenplay(root)
    errors = list(screen_errors)
    meta_out: dict[str, dict] = {}
    start = float(row.get("t_start") or 0.0)
    end = float(row.get("t_end") or start + duration)
    for did, line in _lines(row).items():
        tm = timing.get(did)
        if not tm or tm.get("text") != line:
            errors.append(f"{did}: board line does not match SCR.md speech-timing")
            continue
        if float(tm.get("end", end)) < start - 0.01 or float(tm.get("start", start)) > end + 0.01:
            errors.append(f"{did}: line timing falls outside previs cut {row.get('cut')}")
        speaker, _speed, _tone = script_meta.get(did, ["", "", ""])
        on = any(name(c) and name(c) in speaker for c in visible) and not any(
            name(c) in speaker for c in _ids(row.get("speakers_offscreen")))
        speaker_id = next((c for c in cast if name(c) and name(c) in speaker), "")
        meta_out[did] = {"speaker": speaker, "speaker_id": speaker_id, "onscreen": on}
    return meta_out, errors


def compile_previs_unit(root: Path, unit: dict, direction: dict, families: dict, host: str | None,
                        fallback_model: str | None = None) -> tuple[dict | None, list[str], list[str]]:
    """Compile one standalone previs generation unit into canonical production artifacts.

    v1 implements the verified ``source_edit``/motion-transfer route. Guided
    ``motion_reference`` routing remains deliberately blocked here until guided full-scene
    compiler integration and host ordering evidence are complete; it must never silently
    fall back to ordinary generation.
    """
    root = Path(root)
    warnings: list[str] = []
    errors: list[str] = []
    rows = unit.get("cuts") or []
    if len(rows) != 1:
        return None, warnings, [f"{unit.get('unit_id')}: previs unit must contain exactly one cut"]
    row = rows[0]
    cut = str(row.get("cut") or "").strip()
    usage = str(unit.get("previs_usage") or "source_edit").strip()
    if usage != "source_edit":
        return None, warnings, [f"{unit.get('unit_id')}: previs_usage={usage} is unsupported_unverified"]

    models = direction.get("models") or {}
    use = models.get(unit.get("gen")) or fallback_model or direction.get("model")
    if not use:
        return None, warnings, [f"{unit.get('unit_id')}: target model is required"]
    try:
        card = mc.resolve(use, host=host)
    except KeyError as exc:
        return None, warnings, [f"{unit.get('unit_id')}: {exc.args[0]}"]
    family = families.get(card["family"])
    if family is None:
        return None, warnings, [f"{unit.get('unit_id')}: model family {card['family']} is missing"]
    profile = family.get("edit_prompt_profile") if usage == "source_edit" else family.get("previs_profile")
    if not profile:
        return None, warnings, [f"{unit.get('unit_id')}: unsupported_unverified: {usage} previs routing is not verified for family {card['family']}"]
    if card["status"] != "active":
        errors.append(f"{unit.get('unit_id')}: model {card['id']} is {card['status']} on Higgsfield")
    roles = (card.get("spec") or {}).get("roles") or {}
    if not (roles.get("video_references") or {}).get("max"):
        errors.append(f"{unit.get('unit_id')}: unsupported_no_video: {card['id']} has no video reference slot for a previs plate")
    image_cap = (roles.get("image_references") or {}).get("max")
    if not image_cap:
        errors.append(f"{unit.get('unit_id')}: unsupported_unverified: {card['id']} has no verified image reference slot cap for a previs edit")
    explicit_host = str(card.get("host") or "").strip()
    provider_host = str(card.get("provider") or "").strip().lower() if card.get("family") == "edit" else ""
    bound_host = explicit_host or provider_host
    binding: dict[str, str] | None = None
    capability: dict[str, Any] | None = None
    if not bound_host:
        errors.append(f"{unit.get('unit_id')}: unsupported_unverified: no explicit host binding for {card['id']}")
    else:
        try:
            binding = mb.resolve_binding(card["id"], bound_host)
        except KeyError as exc:
            errors.append(f"{unit.get('unit_id')}: unsupported_unverified: {exc.args[0]}")
    if binding is not None and binding["status"] == "unsupported":
        errors.append(f"{unit.get('unit_id')}: unsupported_unverified: binding for {card['id']} on {bound_host} is marked unsupported")
    if binding is not None and bound_host:
        try:
            capability = hc.resolve_capability(bound_host, binding["target_model"])
        except KeyError as exc:
            errors.append(f"{unit.get('unit_id')}: unsupported_unverified: {exc.args[0]}")
    if capability is not None:
        if capability["prompt_card"] != card["id"]:
            errors.append(f"{unit.get('unit_id')}: host capability prompt_card {capability['prompt_card']} does not match {card['id']}")
        if capability["generation_mode"] != "video_edit":
            errors.append(f"{unit.get('unit_id')}: host capability generation_mode must be video_edit")
        if capability["previs_usage"] != usage:
            errors.append(f"{unit.get('unit_id')}: host capability previs_usage {capability['previs_usage']} does not match {usage}")
        expected_semantics = "edit_source" if usage == "source_edit" else "guided_reference"
        if capability["video_reference_semantics"] != expected_semantics:
            errors.append(f"{unit.get('unit_id')}: unsupported_unverified: host video semantics {capability['video_reference_semantics']} do not match {usage}")
        if usage == "motion_reference" and not capability["verified"]:
            errors.append(f"{unit.get('unit_id')}: unsupported_unverified: guided video-reference semantics are not locally verified")
        if usage == "source_edit" and capability["evidence_level"] not in {"vendor_spec", "higgsfield_catalog", "local_verified"}:
            errors.append(f"{unit.get('unit_id')}: unsupported_unverified: edit-source host semantics lack direct catalog or local evidence")
        if capability["max_video_refs"] < 1 or not capability["source_video_required"]:
            errors.append(f"{unit.get('unit_id')}: unsupported_no_video: host capability has no required previs plate video slot")
        if not capability["max_image_refs"]:
            errors.append(f"{unit.get('unit_id')}: unsupported_unverified: host capability has no verified image reference slot cap for a previs edit")
        if capability["reference_order_semantics"] == "unknown":
            errors.append(f"{unit.get('unit_id')}: unsupported_unverified: host reference ordering semantics are unknown")
        if image_cap and capability["max_image_refs"]:
            image_cap = min(int(image_cap), int(capability["max_image_refs"]))

    reference_ir, ir_warnings, ir_errors, evidence = build_previs_reference_ir(root, cut, rows)
    warnings += [f"{unit.get('unit_id')}: {w}" for w in ir_warnings]
    errors += [f"{unit.get('unit_id')}: {e}" for e in ir_errors]
    if capability is not None and not ir_errors:
        video_count = sum(1 for item in reference_ir if item.get("kind") == "video")
        audio_count = sum(1 for item in reference_ir if item.get("kind") == "audio")
        if video_count > int(capability["max_video_refs"]):
            errors.append(f"{unit.get('unit_id')}: {video_count} video references exceed host capability cap {capability['max_video_refs']}")
        if audio_count > int(capability["max_audio_refs"]):
            errors.append(f"{unit.get('unit_id')}: {audio_count} audio references exceed host capability cap {capability['max_audio_refs']}")
    if errors:
        return None, warnings, errors

    plate_meta = evidence.get("plate_meta") or {}
    frames, fps = plate_meta.get("frames"), plate_meta.get("fps")
    try:
        positive_plate = float(frames) > 0 and float(fps) > 0
    except (TypeError, ValueError):
        positive_plate = False
    if not positive_plate:
        errors.append(f"{unit.get('unit_id')}: plate_meta frames/fps must be positive")
    duration = float(evidence.get("duration_s") or 0.0)
    if duration <= 0:
        errors.append(f"{unit.get('unit_id')}: positive plate duration evidence is required")
    spec_duration = (card.get("spec") or {}).get("duration") or {}
    if spec_duration.get("max") and duration > float(spec_duration["max"]) + 0.01:
        errors.append(f"{unit.get('unit_id')}: plate duration {duration:.1f}s exceeds {card['id']} maximum {spec_duration['max']}s")
    if capability is not None:
        cap_duration = capability.get("duration") or {}
        max_source = cap_duration.get("max_source_s")
        if max_source is not None and duration > float(max_source) + 0.01:
            errors.append(f"{unit.get('unit_id')}: plate duration {duration:.1f}s exceeds host capability duration cap {max_source}s")
        min_s, max_s = cap_duration.get("min_s"), cap_duration.get("max_s")
        if cap_duration.get("policy") in {"fixed", "bounded_output"}:
            if min_s is not None and duration < float(min_s) - 0.01:
                errors.append(f"{unit.get('unit_id')}: plate duration {duration:.1f}s is below host capability duration minimum {min_s}s")
            if max_s is not None and duration > float(max_s) + 0.01:
                errors.append(f"{unit.get('unit_id')}: plate duration {duration:.1f}s exceeds host capability duration cap {max_s}s")
        if direction.get("resolution") and capability.get("resolutions") and direction["resolution"] not in capability["resolutions"]:
            errors.append(f"{unit.get('unit_id')}: resolution {direction['resolution']} not supported by host capability ({', '.join(capability['resolutions'])})")
        if direction.get("aspect") and capability.get("aspects") and direction["aspect"] not in capability["aspects"]:
            errors.append(f"{unit.get('unit_id')}: aspect {direction['aspect']} not supported by host capability ({', '.join(capability['aspects'])})")
    for key, options in (("resolution", "resolutions"), ("aspect", "aspect_ratios")):
        if direction.get(key) and (card.get("spec") or {}).get(options) and direction[key] not in (card.get("spec") or {}).get(options):
            errors.append(f"{unit.get('unit_id')}: {key} {direction[key]} not supported by {card['id']} ({', '.join((card.get('spec') or {}).get(options))})")
    if errors:
        return None, warnings, errors

    cd = (direction.get("cuts") or {}).get(cut) or {}
    missing = [field for field, _label in FIELDS if not str(cd.get(field) or "").strip()]
    if missing:
        errors.append(f"{cut}: scene-direction missing {', '.join(missing)}")
    if errors:
        return None, warnings, errors

    image_refs: list[dict] = []
    tag_style = str(profile.get("image_tag_style") or "@Image {n}")
    for item in reference_ir:
        if item.get("kind") != "image":
            continue
        tagged = dict(item)
        tagged["tag"] = tag_style.format(n=int(item.get("slot_index") or 0))
        image_refs.append(tagged)
    if image_cap and len(image_refs) > int(image_cap):
        cap_source = "host capability" if capability is not None and int(capability["max_image_refs"]) <= int(image_cap) else "model card"
        errors.append(f"{unit.get('unit_id')}: {len(image_refs)} image references exceed {cap_source} cap {image_cap}")

    colour_entries: list[dict] = []
    for entry in evidence.get("colour_key") or []:
        subject = str(entry.get("subject") or "").strip()
        match = next((r for r in image_refs if str(r.get("colour_key_subject") or "") == subject), None)
        if match is None:
            errors.append(f"{unit.get('unit_id')}: colour key subject {subject} has no matching image reference")
            continue
        colour_entries.append({**entry, "tag": match["tag"]})
    if errors:
        return None, warnings, errors

    buckets = {"CHR": [], "WRD": []}
    for ident in [i for col in ("characters_visible", "wardrobe") for i in _ids(row.get(col))] + (direction.get("extra_cast") or {}).get(cut, []):
        bucket = buckets.get(ident.split("-")[0])
        if bucket is not None and ident not in bucket:
            bucket.append(ident)
    cast = buckets["CHR"]
    bible = root / "02_bible"
    name = lambda i: _title(bible / f"{i}.md", i)
    visible = _ids(row.get("characters_visible"))
    dialogue_meta, dialogue_errors = _previs_dialogue_meta(root, row, visible, cast, name, duration)
    errors += dialogue_errors
    if errors:
        return None, warnings, errors

    source_info = (direction.get("gens") or {}).get(unit.get("source_gen")) or {}
    camera = _clean_sentence(cd.get("camera"))
    action = _clean_sentence(cd.get("action"))
    beat = f"0.0–{_second_text(duration)}s: {camera}. {action}."
    setting = _clean_sentence(source_info.get("space") or direction.get("space"))
    performance = _clean_sentence(cd.get("performance"))
    video_tag = str(profile.get("video_tag") or "<<<video_1>>>")
    text = render_edit_prompt(
        profile,
        video_tag=video_tag,
        image_refs=image_refs,
        beats=[beat],
        setting=setting,
        performance=performance,
        colour_key=colour_entries,
    )
    if capability is not None and capability.get("prompt_limit_chars") is not None and len(text) > int(capability["prompt_limit_chars"]):
        errors.append(f"{unit.get('unit_id')}: prompt exceeds host capability prompt limit {capability['prompt_limit_chars']} chars")
        return None, warnings, errors

    locks = [f"- 의상: {_section(bible / f'{w}.md', 'prompt') or _section(bible / f'{w}.md', 'anchor')}" for w in buckets["WRD"]]
    locks += [f"- {note}" for note in source_info.get("notes") or []]
    t0 = float(row.get("t_start") or 0.0)
    shot = {"ids": [cut], "cuts": [cut], "a": 0.0, "b": duration,
            "parts": [{"direction": cd, "dialogue": [], "lead": "",
                       "panels": [p.strip() for p in (row.get("panels") or "").split(";") if p.strip()]}],
            "lines": {}}
    unit_host = bound_host
    target_model = binding["target_model"] if binding else card["id"]
    clip = {
        "id": unit["gen"], "gen": unit["gen"], "unit_kind": "previs", "previs_cut": cut,
        "model": target_model, "target_model": target_model, "prompt_card": card["id"],
        "host": unit_host, "model_binding": binding,
        "duration_s": duration, "fps": float(fps), "t0": t0,
        "refs": [{"path": r["path"], "id": r["artifact"], "role": r["role"], "text": r["label"]} for r in reference_ir],
        "shots": [shot], "cast": [(c, name(c), _section(bible / f"{c}.md", "anchor")) for c in cast],
        "locks": locks, "aspect": direction.get("aspect", "16:9"), "look": direction.get("look", "실사 영화 톤, 자연 필름 그레인"),
        "handoff": source_info.get("handoff", ""), "space": setting, "ban": source_info.get("ban", ""),
        "end": source_info.get("end", ""), "has_line": bool(dialogue_meta), "cuts": [cut],
        "generation_mode": "video_edit", "audio_path": "separate", "previs_usage": usage,
        "previs_bundle": evidence.get("previs_bundle"), "motion_class": evidence.get("motion_class"),
        "resolution": direction.get("resolution"), "colour_key": list(evidence.get("colour_key") or []),
        "reference_ir": reference_ir, "text": text,
        "host_capability": hc.public_evidence(capability) if capability is not None else None,
    }

    qa_prompt, qa_meta = render_qa_vpr(clip, reference_ir, [shot], {})
    qa_meta = {**qa_meta, "dialogue": dialogue_meta}
    clip["qa_prompt"] = qa_prompt
    try:
        sidecar = build_sidecar(root, clip, reference_ir, (qa_prompt, qa_meta), unit)
        sidecar.update({
            "model_binding": binding,
            "host_capability": clip["host_capability"],
            "previs_bundle": evidence.get("previs_bundle"),
            "previs_usage": usage,
            "motion_class": evidence.get("motion_class"),
            "fps": float(fps),
        })
        if direction.get("resolution"):
            sidecar["resolution"] = direction.get("resolution")
        clip["production_sidecar"] = sidecar
        clip["production_refplan"] = build_refplan(root, clip, reference_ir, rows, sidecar)
    except ValueError as exc:
        errors.append(f"{unit.get('unit_id')}: {exc}")
        return None, warnings, errors
    return clip, warnings, errors


def compile_project(root: Path, model: str | None = None, host: str | None = None) -> dict:
    root = Path(root)
    with (root / "04_board/index.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    direction = json.loads((root / "06_prompt/scene-direction.json").read_text(encoding="utf-8"))
    post_owned_dialogue = _post_owned_dialogue(rows)
    if post_owned_dialogue:
        for row in rows:
            if set(_lines(row)) & post_owned_dialogue:
                row["cut_audio_path"] = "separate"
    cuts_dir, gens_dir = direction.get("cuts") or {}, direction.get("gens") or {}
    from cp2 import stage_gate as _stage_gate  # noqa: PLC0415
    preprod_mode = _stage_gate.preprod_mode(root)
    is_frame_driven = preprod_mode == "frame_driven"
    timing, meta, errors = _screenplay(root)
    warnings: list[str] = []
    families = mc.load_families()
    bible = root / "02_bible"
    name = lambda i: _title(bible / f"{i}.md", i)
    host = host or direction.get("host")

    units, partition_errors = partition_units(rows)
    errors += partition_errors
    normal_units = [u for u in units if u["kind"] == "normal"]
    previs_units = [u for u in units if u["kind"] == "previs"]
    normal_unit_by_gen = {u["gen"]: u for u in normal_units}
    gens: dict[str, list[dict]] = {u["gen"]: u["cuts"] for u in normal_units}

    clips, spoken, bad_lines = [], [], set()
    for gen, gen_cuts in gens.items():
        info = gens_dir.get(gen)
        if info is None:
            errors.append(f"{gen}: gens entry missing in scene-direction.json")
            continue
        use = (direction.get("models") or {}).get(gen) or model or direction.get("model") or "seedance_2_6"
        try:
            card = mc.resolve(use, host=host)
        except KeyError as exc:
            errors.append(f"{gen}: {exc.args[0]}")
            continue
        family, spec = families[card["family"]], card["spec"]
        if card["status"] != "active":
            errors.append(f"{gen}: model {card['id']} is {card['status']} on Higgsfield")
            continue
        if not family.get("compilable", True):
            errors.append(f"{gen}: model {card['id']} cannot compile a scene prompt ({family.get('reason')})")
            continue
        for key, options in (("resolution", "resolutions"), ("aspect", "aspect_ratios")):
            if direction.get(key) and spec.get(options) and direction[key] not in spec[options]:
                errors.append(f"{gen}: {key} {direction[key]} not supported by {card['id']} ({', '.join(spec[options])})")
        for flag, message in (("held", "보류된 제원 변경 있음, 이전 제원으로 컴파일"),):
            if card.get(flag):
                warnings.append(f"{gen}: {card['id']} {message}: {card[flag]}")
        if family.get("needs_review"):
            warnings.append(f"{gen}: {card['id']} has no writer family (generic)")
        if not family.get("verified", False):
            warnings.append(f"{card['id']}: {card['family']} 문법은 생성으로 검증되지 않음")

        parts_of, split_errors = split_clips(gen_cuts, spec.get("duration") or {})
        errors += [f"{gen}: {e}" for e in split_errors]
        suffix = (lambda k: "abcdefghijklmnopqrstuvwxyz"[k]) if len(parts_of) > 1 else (lambda k: "")
        num = gen.split("-", 1)[1]
        for k, cuts in enumerate(parts_of):
            clip_id = f"VPR-{num}{suffix(k)}"
            t0, t1 = float(cuts[0]["t_start"]), float(cuts[-1]["t_end"])
            dur = request_duration(t1 - t0, spec.get("duration") or {})
            if dur > math.ceil(t1 - t0 - 0.01):
                warnings.append(f"{clip_id}: 보드 {t1 - t0:.1f}s를 모델 길이 {dur}s로 생성, 남는 구간은 편집에서 자름")
            buckets = {"CHR": [], "WRD": [], "LOC": [], "PRP": []}
            for r in cuts:
                found = [i for col in ("characters_visible", "location", "props", "wardrobe") for i in _ids(r.get(col))]
                for ident in found + (direction.get("extra_cast") or {}).get(r["cut"], []):
                    bucket = buckets.get(ident.split("-")[0])
                    if bucket is not None and ident not in bucket:
                        bucket.append(ident)
            cast, wardrobes = buckets["CHR"], buckets["WRD"]
            refs, ref_warn, ref_err = select_refs(root, cuts, cast, wardrobes, buckets["LOC"], buckets["PRP"], spec, name)
            warnings += [f"{clip_id}: {w}" for w in ref_warn]
            errors += [f"{clip_id}: {e}" for e in ref_err]

            shots: list[dict] = []
            dialogue_meta: dict[str, dict] = {}
            clip_frame_notes: list[str] = []
            if info.get("frame_refinement_note"):
                gn = info["frame_refinement_note"]
                clip_frame_notes.append(json.dumps(gn, ensure_ascii=False) if isinstance(gn, dict) else str(gn).strip())
            for r in cuts:
                cid = r["cut"]
                cd = cuts_dir.get(cid) or {}
                cut_frn = cd.get("frame_refinement_note")
                if cut_frn:
                    clip_frame_notes.append(
                        f"{cid}: {json.dumps(cut_frn, ensure_ascii=False) if isinstance(cut_frn, dict) else str(cut_frn).strip()}"
                    )
                missing = [f for f, _ in FIELDS if not str(cd.get(f) or "").strip()]
                if missing and not (is_frame_driven and (cut_frn or info.get("frame_refinement_note"))):
                    errors.append(f"{cid}: scene-direction missing {', '.join(missing)}")
                a, b = float(r["t_start"]) - t0, float(r["t_end"]) - t0
                said_here, dialogue = {}, []
                visible = _ids(r.get("characters_visible"))
                for did, line in _lines(r).items():
                    post_owned = did in post_owned_dialogue
                    if did in spoken and not post_owned:
                        dialogue.append(f"Dialogue: {did} from the previous SHOT continues uninterrupted")
                        continue
                    if not post_owned:
                        spoken.append(did)
                    tm = timing.get(did)
                    if not tm or tm.get("text") != line:
                        bad_lines.add(did)
                        errors.append(f"{did}: board line does not match SCR.md speech-timing")
                        continue
                    if not post_owned and not family.get("audio", True):
                        errors.append(f"{did}: {card['id']} has no native audio, dialogue cannot be generated")
                        continue
                    speaker, speed, tone = meta.get(did, ["", "", ""])
                    on = any(name(c) and name(c) in speaker for c in visible) and not any(
                        name(c) in speaker for c in _ids(r.get("speakers_offscreen")))
                    if not post_owned and tm["end"] - t0 > dur + 0.01:
                        errors.append(f"{did}: line runs past the end of {clip_id} ({tm['end'] - t0:.1f}s > {dur}s)")
                    where = "on-screen, lip-synced" if on else "off-screen voice, no on-screen character moves their mouth"
                    if on and any(name(c) in speaker for c in direction.get("no_lipsync") or []):
                        where = "on-screen speaker, mouth stays closed"
                    speaker_id = next((c for c in cast if name(c) and name(c) in speaker), "")
                    speaker_en = _en_display_name(bible / f"{speaker_id}.md", speaker) if speaker_id else speaker
                    dialogue_meta[did] = {"speaker": speaker_en, "speaker_id": speaker_id, "onscreen": on}
                    if post_owned:
                        dialogue.append(f"Dialogue {did}: do not generate spoken audio; final voice is added in postproduction.")
                    else:
                        said_here[did] = line
                        dialogue.append(line_text(family["writer"], did, tm, t0, speaker_en, speed, tone, where, "Korean"))
                part = {"direction": cd, "dialogue": dialogue, "lead": "",
                        "panels": [p.strip() for p in (r.get("panels") or "").split(";") if p.strip()]}
                if shots and b - a < SHORT_CUT_S:
                    part["lead"] = f"Continued ({a:.1f}s~) {cid}"
                    shots[-1]["ids"].append(cid)
                    shots[-1]["b"] = b
                    shots[-1]["parts"].append(part)
                    shots[-1]["lines"].update(said_here)
                else:
                    shots.append({"ids": [cid], "a": a, "b": b, "parts": [part], "lines": said_here})

            locks = [
                f"- Wardrobe: {_section(bible / f'{w}.md', 'prompt_en') or _section(bible / f'{w}.md', 'anchor_en') or _section(bible / f'{w}.md', 'prompt') or _section(bible / f'{w}.md', 'anchor')}"
                for w in wardrobes
            ]
            locks += [f"- {note}" for note in info.get("notes") or []]
            first, last = k == 0, k == len(parts_of) - 1
            clip = {"id": clip_id, "gen": gen, "model": card["id"], "target_model": card["id"], "prompt_card": card["id"],
                    "host": card.get("host") or host or "", "duration_s": dur, "t0": t0, "refs": refs, "shots": shots,
                    "cast": [
                        (c, _en_display_name(bible / f"{c}.md", name(c)), _section(bible / f"{c}.md", "anchor_en") or _section(bible / f"{c}.md", "anchor"))
                        for c in cast
                    ],
                    "locks": locks,
                    "strict_english": bool(direction.get("strict_english", False)),
                    "aspect": direction.get("aspect", "16:9"), "look": direction.get("look", "live-action cinema tone, natural film grain"),
                    "handoff": info.get("handoff", "") if first else f"Continue from the last frame of previous clip VPR-{num}{suffix(k - 1)}",
                    "space": info.get("space", ""), "ban": info.get("ban", ""),
                    "end": info.get("end", "") if last else "Final motion carries seamlessly into the next clip",
                    "has_line": any(s["lines"] for s in shots), "cuts": [r["cut"] for r in cuts],
                    "preprod_mode": preprod_mode,
                    **({"frame_refinement_note": clip_frame_notes[0] if len(clip_frame_notes) == 1 else clip_frame_notes} if clip_frame_notes else {}),
                    **{k: info[k] for k in ("acting_sub_beats", "facs_acting", "listener_reaction", "vocal_dynamics", "acting_restraints", "word_triggers", "shot_continuity_anchors", "core_mandate", "spatial_identity_lock") if info.get(k)}}
            # DES-102 / DES-103 W1: auto-generate 06_prompt/acting-plan-v1.json on dialogue scenes if absent or stale
            from cp2 import cinematic_acting as _ca_spc  # noqa: PLC0415
            _ap_file = root / "06_prompt" / "acting-plan-v1.json"
            _scr_cand = next((p for sub in ("01_story", "01_script") if (root / sub).is_dir() for p in sorted((root / sub).glob("SCR*.md"))), None)
            if clip["has_line"] and _scr_cand is not None:
                _need_plan = (not _ap_file.is_file()) or (_scr_cand.stat().st_mtime > _ap_file.stat().st_mtime)
                if _need_plan:
                    try:
                        import acting_planner as _ap_mod  # noqa: PLC0415

                        _auto_plan = _ap_mod.plan_project(root, model_id=card["id"], host=card.get("host") or host)
                        _ap_file.parent.mkdir(parents=True, exist_ok=True)
                        _ap_file.write_text(json.dumps(_auto_plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    except Exception:
                        pass
            _spc_scenes = [
                m.group(0)
                for r in cuts
                for m in [re.search(r"\bS\d{2}\b", str(r.get("scene") or r.get("cut") or ""))]
                if m
            ]
            for _ak, _av in _ca_spc.load_acting_plan_for_gen(root, gen, scene_ids=_spc_scenes).items():
                if _ak not in clip and _av:
                    clip[_ak] = _av
            clip["reference_ir"] = []
            if (root / "ledger.json").is_file():
                reference_ir, ir_warnings, ir_errors = build_reference_ir(root, clip, cuts)
                clip["reference_ir"] = reference_ir
                warnings += [f"{clip_id}: {w}" for w in ir_warnings]
                errors += [f"{clip_id}: {e}" for e in ir_errors]
                if reference_ir:
                    qa_prompt, qa_meta = render_qa_vpr(clip, reference_ir, shots, dialogue_meta)
                    qa_meta = {**qa_meta, "dialogue": dialogue_meta}
                    unit = normal_unit_by_gen.get(gen)
                    try:
                        clip["production_sidecar"] = build_sidecar(root, clip, reference_ir, (qa_prompt, qa_meta), unit or {})
                        clip["production_refplan"] = build_refplan(root, clip, reference_ir, rows, clip["production_sidecar"])
                    except ValueError as exc:
                        errors.append(f"{clip_id}: {exc}")
                    else:
                        clip["qa_prompt"] = qa_prompt
            if not any(e.startswith(f"{gen}:") for e in errors):
                clip["text"] = render(card, family, clip)
                rule_err, rule_warn = check_rules(card, family, clip, clip["text"])
                errors += [f"{clip_id}: {e}" for e in rule_err]
                warnings += [f"{clip_id}: {w}" for w in rule_warn]
                for shot in shots:
                    shot["cuts"] = shot["ids"]
                clips.append(clip)

    for unit in previs_units:
        previs_clip, previs_warnings, previs_errors = compile_previs_unit(
            root, unit, direction, families, host, fallback_model=model)
        warnings += previs_warnings
        errors += previs_errors
        if previs_clip is not None:
            clips.append(previs_clip)

    if not errors:
        normal_cut_ids = [r["cut"] for u in normal_units for r in u["cuts"]]
        previs_dialogue = {did for u in previs_units for r in u["cuts"] for did in _lines(r)}
        errors = verify_sync(clips, normal_cut_ids, timing, generation_exempt=previs_dialogue)
    else:
        for did in sorted(set(timing) - set(spoken) - bad_lines):
            errors.append(f"{did}: in SCR.md but on no board cut")
    if errors:
        return {"ok": False, "errors": errors, "warnings": list(dict.fromkeys(warnings)),
                "gens": list(gens), "clips": [c["id"] for c in clips],
                "units": [u["unit_id"] for u in units], "previs_units": [u["unit_id"] for u in previs_units]}
    production_clips = [c for c in clips if c.get("production_sidecar")]
    try:
        write_outputs(root, clips, automatic_previs_gens={u["gen"] for u in previs_units})
    except ValueError as exc:
        return {"ok": False, "errors": [str(exc)], "warnings": list(dict.fromkeys(warnings)),
                "gens": list(gens), "clips": [c["id"] for c in clips],
                "units": [u["unit_id"] for u in units], "previs_units": [u["unit_id"] for u in previs_units]}
    baseline_clips = [c for c in production_clips if c.get("unit_kind") != "previs"]
    if baseline_clips:
        first_hashes = baseline_clips[0]["production_sidecar"].get("fixed_block_hash") or {}
        if first_hashes:
            _baseline_path, baseline_action = write_fixed_baseline(root, first_hashes)
            if not baseline_clips[0]["production_sidecar"].get("fixed_block_baseline"):
                warnings.append(baseline_action)
    return {"ok": True, "errors": [], "warnings": list(dict.fromkeys(warnings)),
            "gens": list(gens), "clips": [c["id"] for c in clips],
            "units": [u["unit_id"] for u in units], "previs_units": [u["unit_id"] for u in previs_units]}


def _json_bytes(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _write_bytes_verified(path: Path, payload: bytes) -> str:
    """Write exact bytes once and return their digest, rejecting write corruption.

    The digest is calculated from the replacement bytes before the write. The
    file is verified after one atomic replace; a mismatch raises before callers
    write batch.json, so a hash can never describe bytes that were later
    overwritten by this emitter.
    """
    digest = hashlib.sha256(payload).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        return digest
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(payload)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != digest:
            raise ValueError(f"{path}: byte/hash mismatch before replacement")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"{path}: byte/hash mismatch after replacement; batch was not written")
    return digest


def _payload_output(root: Path, clip: dict[str, Any]) -> tuple[Path, bytes] | None:
    raw = str(clip.get("payload_json") or "").strip().replace("\\", "/")
    if not raw:
        return None
    path = Path(raw)
    if path.is_absolute():
        try:
            raw = path.resolve().relative_to(root.resolve()).as_posix()
        except (OSError, ValueError) as exc:
            raise ValueError(f"payload_json must be project-local: {raw}") from exc
    if (raw.startswith("../") or raw == ".." or raw.startswith("./") or not raw.startswith("06_prompt/")
            or any(part in ("", ".", "..") for part in raw.split("/"))):
        raise ValueError(f"payload_json must be a normalized 06_prompt project-relative path: {raw}")
    if "payload" in clip:
        payload = _json_bytes(clip["payload"])
    elif "payload_bytes" in clip:
        value = clip["payload_bytes"]
        payload = value if isinstance(value, bytes) else str(value).encode("utf-8")
    else:
        raise ValueError(f"{clip.get('id', '<unknown>')}: payload_json is present without emitter-owned payload bytes")
    return root / raw, payload


def write_outputs(root: Path, clips: list[dict[str, Any]], automatic_previs_gens: Iterable[str] | None = None) -> None:
    out_dir = root / "06_prompt"
    stale_dir = out_dir / "_stale"
    production_clips = [c for c in clips if c.get("production_sidecar") or c.get("production_refplan")]
    batch_doc = None
    if production_clips:
        batch_doc = build_batch(root, production_clips, automatic_previs_gens=automatic_previs_gens or ())

    prepared: list[tuple[Path, bytes]] = []
    written_names: dict[str, set[str]] = {}
    for c in clips:
        if c.get("qa_prompt"):
            prompt_md = c["qa_prompt"]
        else:
            head = (f"# {c['gen']} ({c['id']}) — {c['cuts'][0]}..{c['cuts'][-1]}\n\n- 모델 `{c['model']}` · `{c['duration_s']}s`\n\n"
                    "## 업로드 순서\n" + "".join(f"{i}. `{r['path']}` ({r['role']})\n" for i, r in enumerate(c["refs"], 1))
                    + "\n## 제출 프롬프트\n\n```\n")
            prompt_md = head + c["text"] + "```\n"
        map_payload = c.get("production_sidecar") or {
            "id": c["id"], "gen": c["gen"], "model": c["model"], "duration_s": c["duration_s"], "global_offset_s": c["t0"],
            "cuts": c["cuts"], "references": [{"path": r["path"], "role": r["role"]} for r in c["refs"]],
        }
        map_bytes = _json_bytes(map_payload)
        outputs = [
            (out_dir / f"{c['id']}.md", prompt_md.encode("utf-8")),
            (out_dir / f"{c['id']}.{artifact_model_name(c['model'])}.compiled.txt", c["text"].encode("utf-8")),
            (out_dir / f"{c['id']}.map.json", map_bytes),
        ]
        if c.get("production_refplan"):
            refplan_bytes = _json_bytes(c["production_refplan"])
            outputs.append((out_dir / f"{c['id']}.refplan.json", refplan_bytes))
            if c.get("unit_kind") == "previs" and c.get("previs_cut"):
                previs_dir = root / "04_board" / "previs" / str(c["previs_cut"])
                outputs.append((previs_dir / "gen-map.json", map_bytes))
                outputs.append((previs_dir / "gen-refplan.json", refplan_bytes))
        payload_output = _payload_output(root, c)
        if payload_output is not None:
            outputs.append(payload_output)
        prepared.extend(outputs)
        written_names[c["id"]] = {path.name for path, _payload in outputs if path.parent == out_dir}

    # Write the complete same-unit replacement set first. batch.json is last:
    # if any byte verification fails, freeze never sees a partially valid batch.
    for path, payload in prepared:
        _write_bytes_verified(path, payload)
    if batch_doc is not None:
        _write_bytes_verified(out_dir / "batch.json", _json_bytes(batch_doc))

    if batch_doc is not None:
        for gen in {c["gen"] for c in clips}:
            num = gen.split("-", 1)[1]
            keep = set().union(*(written_names.get(c["id"], set()) for c in clips if c["gen"] == gen))
            for path in out_dir.glob(f"VPR-{num}*"):
                if path.name.endswith(".refplan.json"):
                    continue
                if re.match(rf"VPR-{num}[a-z]?\.", path.name) and path.name not in keep and path.is_file():
                    stale_dir.mkdir(exist_ok=True)
                    shutil.move(path, stale_dir / path.name)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--host", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = compile_project(args.project, args.model, args.host)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"{'OK' if res['ok'] else 'BLOCKED'}: {len(res['gens'])} GEN, {len(res['clips'])} clip, {len(res['warnings'])} warning")
        for e in res["errors"]:
            print(f"ERROR {e}", file=sys.stderr)
        for w in res["warnings"]:
            print(f"WARN {w}", file=sys.stderr)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
