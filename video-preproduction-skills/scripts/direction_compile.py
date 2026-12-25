#!/usr/bin/env python3
"""Compile board direction (emotion/rule ids, character profiles, ENV/LOC state) into per-cut prompt clauses (DES-61 §5).

  compile   write 04_board/direction/direction-packet-v1.json for a project
  attach    copy a GEN's clauses and the packet hash into its VPR sidecar (`direction_clauses`, `direction_packet_sha256`)

Nothing here calls a provider. The packet is derived data: its `inputs_sha256` changes whenever any input changes, so a stale
packet is detectable (gate code DG02). Clauses keep the matrix language (`lang`); `prompt_language: en` injects only English clauses.
Conflict order: physical state (ENV/LOC) > matrix default > PAD approximation. A genre DIR layer is not consumed yet (recorded).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acoustic_profile  # noqa: E402
import bible_blocks  # noqa: E402
import direction_matrix as dm  # noqa: E402
import emotion_action_data as ead  # noqa: E402
import emotion_pad  # noqa: E402
import envstate  # noqa: E402
import expression_profile  # noqa: E402

PACKET = "04_board/direction/direction-packet-v1.json"
PRIORITY = ("camera", "facs_expression", "facs_expression_en", "expression", "expression_en", "physical_lock", "physical_lock_en", "light", "light_en", "technique_ko", "technique_en", "environment", "makeup", "extras", "extras_en")   # truncation drops from the end
DEFAULT_BUDGET = 600
NIGHT_TERMS = ("자연광", "창가", "햇빛", "태양")


def mode() -> str:
    m = os.environ.get("CP2_DIRECTION", "warning").strip().lower()
    return m if m in ("off", "warning", "on") else "warning"


SONIC_COMPILE = "04_board/direction/sonic-dramaturgy-compile.json"


def sonic_mode() -> str:
    m = os.environ.get("CP2_SONIC_DRAMATURGY", "warning").strip().lower()
    return m if m in ("off", "warning", "on") else "warning"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _ids(text: str, prefix: str) -> list[str]:
    return list(dict.fromkeys(re.findall(rf"{prefix}-\d+", text or "")))


def _doc_text(project: Path, artifact: str) -> str | None:
    """Current text of a bible artifact id (no version suffix needed), via the ledger."""
    from cp2.ledger import Ledger  # noqa: PLC0415
    book = Ledger.load(project)
    versions = book.artifacts.get(artifact) or []
    cur = [v for v in versions if v.get("status") == "current"]
    if not cur:
        return None
    p = project / cur[-1]["path"]
    return p.read_text(encoding="utf-8") if p.is_file() else None


def _board(project: Path) -> list[dict]:
    with (project / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if (r.get("cut") or "").strip()]


def resolve_emotion(row: dict, indexes: dict) -> dict:
    """Exact emotion_id, else a suggestion from emotion_tag (approximated), else none. PAD input is handled by `emotion_pad`."""
    eid = (row.get("emotion_id") or "").strip()
    if eid and eid in indexes["emotion"]:
        return {"id": eid, "source": "exact", "approximated": False, "row": indexes["emotion"][eid]}
    tag = (row.get("emotion_tag") or "").strip()
    if tag:
        sug = dm.suggest_emotions(tag, top=1)
        if sug.get("matches"):
            top = sug["matches"][0]
            return {"id": top["emotion_id"], "source": "tag_suggest", "approximated": True, "row": indexes["emotion"][top["emotion_id"]],
                    "note": f"suggested from emotion_tag {tag!r}; confirm"}
    return {"id": None, "source": "none", "approximated": False, "row": None}


def _clause(text: str, source_rule: str, evidence: str, confidence: str, lang: str, approximated: bool) -> dict:
    return {"text": text, "source_rule": source_rule, "evidence_refs": evidence, "confidence": confidence, "lang": lang, "approximated": approximated}


def compile_cut(project: Path, row: dict, indexes: dict, family: dict, cache: dict, facs_map: dict | None = None, scene_locks: list[dict] | None = None) -> dict:
    cut = row["cut"].strip()
    emo = resolve_emotion(row, indexes)
    packet = {"cut": cut, "emotion": {k: emo[k] for k in ("id", "source", "approximated") if k in emo}, "clauses": {}, "never": [], "resolution": []}
    if emo.get("note"):
        packet["emotion"]["note"] = emo["note"]
    clauses = packet["clauses"]
    row_e = emo["row"]
    facs_scope = str(row.get("facs_subject_scope") or "").strip().lower()
    human_expression_subject = facs_scope not in ("nonhuman", "machine", "creature", "none")
    explicit_sg_id = (row.get("sg_rule") or "").strip()
    sg_id = explicit_sg_id or (row_e or {}).get("sg_rule", "")
    sg = indexes["shot"].get(sg_id)
    if sg and sg.get("ai_prompt_prefix") and (human_expression_subject or explicit_sg_id):
        clauses["camera"] = _clause(sg["ai_prompt_prefix"], sg_id, "", "I", "en", False)
    elif not human_expression_subject:
        camera_bits = []
        if (row.get("shot_size") or "").strip():
            camera_bits.append(str(row["shot_size"]).strip().upper())
        if (row.get("camera_motion") or "").strip():
            camera_bits.append(str(row["camera_motion"]).strip().replace("_", " "))
        if camera_bits:
            clauses["camera"] = _clause("camera: " + ", ".join(camera_bits), "board-camera", "", "I", "en", False)
    # expression, filtered through the character profile when one exists
    if row_e and human_expression_subject:
        profile = None
        for cid in _ids(" ".join([row.get("speakers_onscreen", ""), row.get("characters_visible", "")]), "CHR"):
            txt = cache.setdefault(("doc", cid), _doc_text(project, cid))
            data = bible_blocks.extract(txt, "expression-profile") if txt else None
            if data and not expression_profile.validate(data):
                profile = data
                break
        out = expression_profile.apply(row_e, profile, family=(family.get(emo["id"]) or {}).get("family"))
        clauses["expression"] = _clause(f"표정: {out['facial_action']}. 동작: {out['body_action']}", emo["id"], row_e.get("evidence_refs", ""), row_e.get("confidence", "I"), "ko", emo["approximated"])
        slug_en = str(row_e.get("emotion_slug") or "").replace("_", " ").strip()
        en_bits = []
        if slug_en:
            en_bits.append(f"restrained {slug_en}" if out["applied"] and out.get("style") in ("suppress", "mask") else slug_en)
        if row_e.get("power_relation"):
            en_bits.append(f"status {str(row_e['power_relation']).replace('_', ' ')}")
        if out["applied"] and profile:
            tells = [str(t.get("channel", "")).replace("_", " ").strip() for t in (profile.get("tells") or []) if isinstance(t, dict) and t.get("channel")]
            if tells:
                en_bits.append(f"micro-tell in {', '.join(tells)}")
        if row_e.get("intensity"):
            en_bits.append(f"intensity {row_e['intensity']}/5")
        if row_e.get("proxemics"):
            en_bits.append(f"distance {str(row_e['proxemics']).replace('_', ' ')}")
        if row_e.get("status_shift"):
            en_bits.append(f"shift {str(row_e['status_shift']).replace('_', ' ')}")
        if en_bits:
            clauses["expression_en"] = _clause(f"acting: {', '.join(en_bits)}", emo["id"], row_e.get("evidence_refs", ""), row_e.get("confidence", "I"), "en", emo["approximated"])
        packet["never"] += out["never"]
        if out["applied"]:
            packet["resolution"].append({"rule": "character_profile", "field": "expression", "style": out["style"]})
    if row_e:
        fam = (family.get(emo["id"]) or {}).get("family")
        if fam:
            packet["emotion"]["family"] = fam
        if row_e.get("intensity"):
            packet["emotion"]["intensity"] = row_e["intensity"]
        facs_row = None
        for cand in ((facs_map or {}).get(emo["id"], []) if human_expression_subject else []):
            try:
                low = int(cand.get("intensity_min") or 1)
                high = int(cand.get("intensity_max") or 5)
                current = int(row_e.get("intensity") or high)
            except (TypeError, ValueError):
                continue
            if low <= current <= high:
                facs_row = cand
                break
        if facs_row:
            ko_bits = [facs_row.get("facial_microaction_ko", ""), f"시선: {facs_row.get('gaze_rule', '')}", f"호흡: {facs_row.get('breath_rule', '')}", f"생리: {facs_row.get('physiology_rule', '')}"]
            en_bits = [f"facial micro-action: {facs_row.get('facial_microaction_en', '')}"]
            clauses["facs_expression"] = _clause("FACS 표정: " + ". ".join(bit for bit in ko_bits if bit), emo["id"], facs_row.get("evidence_refs", ""), facs_row.get("confidence", "I"), "ko", emo["approximated"])
            clauses["facs_expression_en"] = _clause("; ".join(bit for bit in en_bits if bit), emo["id"], facs_row.get("evidence_refs", ""), facs_row.get("confidence", "I"), "en", emo["approximated"])
            packet["emotion"]["facs_rule"] = emo["id"]
            packet["never"] += [n.strip() for n in (facs_row.get("negative_constraints") or "").split("|") if n.strip()]
    lock = ead.scene_lock_for_row(scene_locks or [], row)
    if lock:
        if lock.get("physical_lock"):
            clauses["physical_lock"] = _clause(f"물리 잠금: {lock['physical_lock']}", f"scene-lock:{lock.get('scene', '')}", "", "I", "ko", False)
        if lock.get("physical_lock_en"):
            clauses["physical_lock_en"] = _clause(f"physical lock: {lock['physical_lock_en']}", f"scene-lock:{lock.get('scene', '')}", "", "I", "en", False)
        packet["never"] += [str(n).strip() for n in lock.get("forbidden_motion") or [] if str(n).strip()]
        packet["scene_lock"] = {k: lock[k] for k in ("scene", "protected_partner", "partner_visibility", "threat_visibility") if k in lock}
    # physical state first
    env_state, loc_acoustic = None, None
    for eid in _ids(row.get("location", ""), "ENV"):
        txt = cache.setdefault(("doc", eid), _doc_text(project, eid))
        data = bible_blocks.extract(txt, "state") if txt else None
        if data and not envstate.validate(data):
            env_state = data
            break
    for lid in _ids(row.get("location", ""), "LOC"):
        txt = cache.setdefault(("doc", lid), _doc_text(project, lid))
        data = bible_blocks.extract(txt, "acoustic") if txt else None
        if data and not acoustic_profile.validate(data):
            loc_acoustic = data
            break
    sun_info = envstate.sun(env_state) if env_state else None
    light_id = (row.get("light_color_rule") or "").strip() or (row_e or {}).get("light_color_rule", "")
    light = indexes["light_color"].get(light_id)
    if light:
        source = light["motivated_source"]
        en_source = ""
        if sun_info is not None and sun_info["elevation_deg"] < 0 and any(t in source for t in NIGHT_TERMS):
            lamps = [p["id"] for p in (env_state or {}).get("practicals", []) if p.get("on")]
            source = "실용광(" + ", ".join(lamps) + ")" if lamps else "인공 실용광"
            en_source = f"practical lamp ({', '.join(lamps)})" if lamps else "artificial practical light"
            packet["resolution"].append({"rule": "physical>matrix", "field": "light.motivated_source", "reason": f"sun elevation {sun_info['elevation_deg']} deg (night)"})
        clauses["light"] = _clause(f"조명: {source}, {light['key_direction']}, {light['key_quality']} 광, 대비 {light['contrast_ratio']}, 색온도 {light['color_temp']}",
                                   light_id, light.get("evidence_refs", ""), light.get("confidence", "I"), "ko", bool(emo["approximated"]))
        ct_m = re.search(r'\d{4}K(?:\s*-\s*\d{4}K)?', str(light.get("color_temp") or ""))
        l_bits = [b for b in [
            en_source,
            f"from {str(light.get('key_direction')).replace('_', ' ')}" if light.get("key_direction") else "",
            f"{str(light.get('key_quality') or '').replace('_', ' ')} key" if light.get("key_quality") else "",
            f"contrast {light['contrast_ratio']}" if light.get("contrast_ratio") else "",
            ct_m.group(0) if ct_m else "",
            f"{str(light.get('saturation') or '').replace('_', ' ')} saturation" if light.get("saturation") else "",
        ] if b]
        if l_bits:
            clauses["light_en"] = _clause(f"lighting: {', '.join(l_bits)}", light_id, light.get("evidence_refs", ""), light.get("confidence", "I"), "en", bool(emo["approximated"]))
    tid = (row.get("technique_id") or "").strip()
    if tid:
        import lighting_technique_check as ltc  # noqa: PLC0415
        tech = ltc.load_techniques().get(tid)
        if tech:                                   # unknown ids are LT01 in the checker; the compiler never guesses
            for lang in ("ko", "en"):
                if ltc.phrase(tech, lang):
                    clauses[f"technique_{lang}"] = _clause(ltc.phrase(tech, lang), tid, tech.get("evidence_refs", ""), tech.get("confidence", "I"), lang, False)
    if env_state:
        bits = [f"weather {env_state['weather']['state']}", f"{env_state['wetness']['surface']} surfaces"]
        if sun_info is not None:                      # D7 pilot F4: a generator cannot use a degree figure; say the time of day in words
            el = sun_info["elevation_deg"]
            bits.append("night" if el < -6 else "twilight" if el < 0 else "daytime")
        clauses["environment"] = _clause("environment: " + ", ".join(bits), "ENV state", "", "I", "en", False)
    mk = indexes["makeup"].get((row.get("makeup_rule") or "").strip() or (row_e or {}).get("makeup_rule", ""))
    if mk and mk.get("prompt_lock") and human_expression_subject:
        if packet["never"] is not None and any(r.get("rule") == "character_profile" and r.get("style") in ("suppress", "mask") for r in packet["resolution"]) \
                and re.search(r"\b(tear|tears|tearful|crying|sob)\w*", mk["prompt_lock"], re.I):
            # D7 pilot F6: a suppress/mask profile asks for restraint but the makeup lock asks for visible tears; the clauses are kept (nothing is silently edited), the conflict is recorded
            packet["resolution"].append({"rule": "profile_vs_makeup", "field": "makeup", "reason": f"expression profile is {next(r['style'] for r in packet['resolution'] if r.get('rule') == 'character_profile')} but the makeup lock mentions tears"})
        clauses["makeup"] = _clause(mk["prompt_lock"], mk["makeup_rule"], mk.get("evidence_refs", ""), mk.get("confidence", "I"), "en", False)
    ex = indexes["extras"].get((row.get("extras_rule") or "").strip() or (row_e or {}).get("extras_rule", ""))
    if ex:
        clauses["extras"] = _clause(f"배경 인물: 밀도 {ex['crowd_density']}, {ex['crowd_motion']}, 시선 {ex['eyeline_rule']}", ex["extras_rule"], ex.get("evidence_refs", ""), ex.get("confidence", "I"), "ko", False)
        density_en = str(ex.get("crowd_density") or "").replace("_", " ").strip()
        if density_en:
            clauses["extras_en"] = _clause(f"background extras: {density_en} density, natural unposed motion", ex["extras_rule"], ex.get("evidence_refs", ""), ex.get("confidence", "I"), "en", False)
    sd = indexes["sound"].get((row.get("sound_rule") or "").strip() or (row_e or {}).get("sound_rule", ""))
    if sd:    # feeds the music-score draft only: BGM/OST never goes into a generation prompt (DES-07)
        packet["sound"] = {"rule": sd["sound_rule"], "music_function": sd["music_function"], "music_density": sd["music_density"],
                           "bpm_band": sd["bpm_band"], "ducking_rule": sd["ducking_rule"], "silence_policy": sd["silence_policy"], "inject": False}
    if loc_acoustic:
        packet["acoustic"] = loc_acoustic
    return packet


def inputs_digest(project: Path, rows: list[dict]) -> str:
    h = hashlib.sha256()
    h.update((project / "04_board/index.csv").read_bytes())
    pre = Path(dm.__file__).resolve().parents[1]
    for spec in dm.MATRIX_SPECS.values():
        p = pre / spec["path"]
        if p.is_file():
            h.update(p.read_bytes())
    h.update((pre / "cinematographer/references/shot-grammar-matrix.csv").read_bytes())
    lt_path = pre / "lighting-director/references/lighting-technique-matrix.csv"
    if lt_path.is_file():
        h.update(lt_path.read_bytes())
    efm_path = pre / "performance-director/references/emotion-family-map.csv"
    if efm_path.is_file():
        h.update(efm_path.read_bytes())
    locks_path = project / ead.SCENE_LOCKS
    if locks_path.is_file():
        h.update(locks_path.read_bytes())
    for rid in sorted({i for r in rows for col in ("speakers_onscreen", "characters_visible", "location") for i in re.findall(r"(?:CHR|ENV|LOC)-\d+", r.get(col, "") or "")}):
        t = _doc_text(project, rid)
        h.update(rid.encode() + (t or "").encode("utf-8"))
    return h.hexdigest()


def compile_project(project: Path) -> dict:
    project = Path(project)
    rows = _board(project)
    indexes = dm.load_direction_indexes()
    with (Path(dm.__file__).resolve().parents[1] / "performance-director/references/emotion-family-map.csv").open(newline="", encoding="utf-8") as f:
        family = {r["emotion_id"]: r for r in csv.DictReader(f)}
    cache: dict = {}
    facs_map = dm.load_facs_map()
    scene_locks = ead.load_scene_locks(project)
    cuts = {r["cut"].strip(): compile_cut(project, r, indexes, family, cache, facs_map, scene_locks) for r in rows}
    return {"format": "direction-packet/1", "inputs_sha256": inputs_digest(project, rows), "dir_layer": "not_consumed", "cuts": cuts}


def write_packet(project: Path) -> Path:
    packet = compile_project(project)
    path = Path(project) / PACKET
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return path


def render_for_cuts(packet: dict, cuts: list[str], budget_chars: int = DEFAULT_BUDGET, language: str = "ko") -> dict:
    """Join the clauses of the given cuts under a character budget; later (lower-priority) kinds are dropped first."""
    is_en = (language or "ko").strip().lower().startswith("en")
    items: list[tuple[int, str, str]] = []
    skipped: list[str] = []
    never: list[str] = []
    for cut in cuts:
        p = packet["cuts"].get(cut)
        if not p:
            continue
        never += p.get("never", [])
        for kind in PRIORITY:
            c = p["clauses"].get(kind)
            if not c:
                continue
            if is_en and c["lang"] != "en":
                skipped.append(f"{cut}:{kind}:language")
                continue
            if kind.endswith("_en") and not is_en:
                continue                           # English sibling clauses appear once, only in English prompts
            items.append((PRIORITY.index(kind), cut, c["text"].strip().rstrip(".") + "."))
    dropped: list[str] = []
    kept: list[tuple[str, int, str]] = []
    used = 0
    for pr, cut, t in sorted(items, key=lambda t: (t[0], t[1])):
        if used + len(t) + 1 > budget_chars and kept:
            dropped.append(f"{cut}:{PRIORITY[pr]}:budget")
            continue
        kept.append((cut, pr, t))
        used += len(t) + 1
    multi_cut = len({c for c, _, _ in kept}) > 1
    cut_order = {c: idx for idx, c in enumerate(cuts, 1)}
    text_parts: list[str] = []
    for c_id, _, t in sorted(kept, key=lambda k: (cut_order.get(k[0], 999), k[1])):
        if multi_cut and t.lower().startswith(("wide ", "tight ", "extreme ", "medium ", "close-up", "over-the-shoulder")):
            text_parts.append(f"Shot {cut_order.get(c_id, c_id)}: {t}")
        else:
            text_parts.append(t)
    text = " ".join(text_parts)
    uniq_never = list(dict.fromkeys(never))
    if uniq_never:
        if is_en:
            rendered_never = []
            for n in uniq_never:
                s = n.strip().rstrip(".")
                if s.endswith(" 금지"):
                    body = s[:-3].strip()
                    if re.search(r'[\uac00-\ud7a3]', body):
                        skipped.append(f"never:{body}:ko_in_en")
                        continue
                    rendered_never.append(f"No {body}")
                elif re.search(r'[\uac00-\ud7a3]', s):
                    skipped.append(f"never:{s}:ko_in_en")
                else:
                    rendered_never.append(s)
        else:
            rendered_never = [n.rstrip(".") for n in uniq_never]
        for nv in rendered_never:
            cand = nv + "."
            if used + len(cand) + 1 <= budget_chars or not text:
                text = (text + " " + cand).strip()
                used += len(cand) + 1
            else:
                dropped.append(f"never:{nv[:24]}:budget")
    return {"text": text, "dropped": dropped, "skipped": skipped, "chars": len(text)}


SHARE_OF_PROMPT = 0.25      # design §5: emotion clauses take at most a quarter of the model profile's prompt limit


def budget_for_profile(max_prompt_chars: int | None, share: float = SHARE_OF_PROMPT, floor: int = 120) -> int:
    """Clause budget from the model profile's `max_prompt_chars` (D7 pilot: a fixed 600 is ~40% of a 1500-char limit). With no known limit the legacy default stays."""
    if not isinstance(max_prompt_chars, int) or isinstance(max_prompt_chars, bool) or max_prompt_chars <= 0:
        return DEFAULT_BUDGET
    return max(floor, int(max_prompt_chars * share))


def sonic_audio_candidates(project: Path, cuts: list[str]) -> dict | None:
    """Candidate prompt audio clauses from `sonic-dramaturgy-compile/1` for the given cuts (DES-68 B11).

    The clauses are *candidates*: merging them into the prompt text under budget, filtering negative
    constraints (carried per cut as `negative_constraints`, never pre-merged into the clause) against
    model facts and preserving human-written audio description all stay with the prompt compiler.
    None is returned when the feature is off, the compile is missing, unreadable, not consumable, or
    its SND/board hash does not match the current project bytes (stale compile: SD14 territory —
    never consumed silently)."""
    if sonic_mode() == "off":
        return None
    path = Path(project) / SONIC_COMPILE
    if not path.is_file():
        return None
    try:
        packet = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if packet.get("schema") != "sonic-dramaturgy-compile/1" or packet.get("consumable") is not True:
        return None
    snd = Path(project) / "02_bible/SND.md"
    snd_sha = packet.get("source_snd_sha256")
    if not snd.is_file() or (snd_sha and _sha(snd.read_bytes()) != snd_sha):
        return None
    # Stale check covers the board too: a compile made against an older board must not be
    # consumed just because the SND bytes still match (SD14). A recorded board hash with no
    # board file left is stale, not fresh.
    board_sha = packet.get("board_sha256")
    if board_sha:
        board = Path(project) / "04_board/index.csv"
        if not board.is_file() or _sha(board.read_bytes()) != board_sha:
            return None
    by_cut = {e.get("cut"): e for e in packet.get("cuts") or [] if isinstance(e, dict)}
    clauses = []
    for c in dict.fromkeys(cuts):
        entry = by_cut.get(c) or {}
        clause = (entry.get("prompt_audio_clause") or "").strip()
        if clause:
            # Negative constraints travel separately; the prompt compiler filters them against
            # model facts before appending anything (design 2.6).
            negatives = [n for n in entry.get("negative_constraints") or [] if isinstance(n, str)]
            clauses.append({"cut": c, "clause": clause, "negative_constraints": negatives})
    if not clauses:
        return None
    return {"clauses": clauses, "compile_sha256": _sha(path.read_bytes())}


def attach(project: Path, sidecar: Path, budget_chars: int = DEFAULT_BUDGET, max_prompt_chars: int | None = None) -> dict:
    """Write `direction_clauses` and `direction_packet_sha256` into a VPR sidecar (the sidecar hash is frozen by the GMF).
    `max_prompt_chars` (the model profile limit) overrides `budget_chars` with its 25% share."""
    if max_prompt_chars is not None:
        budget_chars = budget_for_profile(max_prompt_chars)
    project = Path(project)
    packet_path = project / PACKET
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    side = json.loads(Path(sidecar).read_text(encoding="utf-8"))
    cuts = list(dict.fromkeys((s.get("split_from") or s["cut"]) for s in side.get("shots", [])))
    rendered = render_for_cuts(packet, cuts, budget_chars, side.get("prompt_language", "ko"))
    side["direction_clauses"] = rendered["text"]
    side["direction_packet_sha256"] = _sha(packet_path.read_bytes())
    if sonic_mode() != "off":
        sonic = sonic_audio_candidates(project, cuts)
        if sonic:
            side["sonic_audio_clauses"] = sonic["clauses"]
            side["sonic_compile_sha256"] = sonic["compile_sha256"]
        else:
            side.pop("sonic_audio_clauses", None)          # a stale or unconsumable compile must not linger from an earlier attach
            side.pop("sonic_compile_sha256", None)
    Path(sidecar).write_text(json.dumps(side, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return rendered


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("compile"); p.add_argument("--project", type=Path, required=True)
    p = sub.add_parser("attach"); p.add_argument("--project", type=Path, required=True); p.add_argument("--sidecar", type=Path, required=True); p.add_argument("--budget", type=int, default=DEFAULT_BUDGET); p.add_argument("--max-prompt-chars", type=int, help="model profile limit: the clause budget becomes 25%% of it")
    a = ap.parse_args(argv)
    if mode() == "off":
        print("CP2_DIRECTION=off: direction compilation skipped")
        return 0
    if a.cmd == "compile":
        print(write_packet(a.project))
    else:
        print(json.dumps(attach(a.project, a.sidecar, a.budget, a.max_prompt_chars), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
