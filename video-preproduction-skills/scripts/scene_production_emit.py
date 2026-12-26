"""Production sidecar emission for the DES-94 scene compiler.

The host-facing scene card and the production QA contract are related but not
interchangeable. This module converts the compiler's ledger-backed reference IR
and compact QA VPR metadata into the sidecar shape that production freeze,
``prompt_lint`` and ``refplan_check`` already understand. It performs no
provider calls and never registers artifacts in the ledger by itself.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from typing import Any, Iterable

from cp2.refplanner import panel_ids
from index_lint import is_none
from refplan_check import MATERIAL_COLUMNS, PREDECESSOR_SLOT, ROLE_MODALITY, VOICE_ROLES, base as plan_base

REFERENCE_KINDS = {"image", "video", "audio"}
UPLOAD_KIND = {"images": "image", "videos": "video", "audio": "audio"}
CANONICAL_SECTION = {"CHR": "anchor", "WRD": "prompt"}


def _sha_file(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _load_artifacts(root: Path) -> dict[str, list[dict[str, Any]]]:
    path = Path(root) / "ledger.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"ledger.json is unreadable: {exc}") from exc
    artifacts = data.get("artifacts")
    if data.get("schema_version") != 1 or not isinstance(artifacts, dict):
        raise ValueError("ledger.json is not schema_version=1 with an artifacts object")
    return artifacts


def _current_pin(root: Path, artifact: str) -> str | None:
    versions = _load_artifacts(root).get(artifact) or []
    current = next((v for v in reversed(versions) if isinstance(v, dict) and v.get("status") == "current"), None)
    if not current:
        return None
    rel = str(current.get("path") or "")
    path = Path(root) / rel
    if not rel or not path.is_file():
        raise ValueError(f"{artifact}@v{current.get('version')}: registered file missing at {rel or '<missing>'}")
    if str(current.get("sha256") or "").lower() != _sha_file(path):
        raise ValueError(f"{artifact}@v{current.get('version')}: registered bytes differ from {rel}")
    return f"{artifact}@v{current.get('version')}"


def _model_facts(root: Path, target_model: str) -> dict[str, Any] | None:
    path = Path(root) / "model-facts" / f"{target_model}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: model facts are unreadable: {exc}") from exc
    facts = data.get("facts") if isinstance(data, dict) else None
    return facts if isinstance(facts, dict) else None


def _ids(value: Any) -> list[str]:
    out: list[str] = []
    for item in str(value or "").split(";"):
        item = item.strip()
        if item:
            out.append(item.split("@", 1)[0])
    return out


def _lines(row: dict[str, Any]) -> dict[str, str]:
    raw = str(row.get("dialogue_text") or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def _number(value: Any) -> float:
    number = float(value)
    return int(number) if number.is_integer() else number


def _speaker_key(info: dict[str, Any], cast_labels: dict[str, str]) -> str:
    explicit = str(info.get("speaker_id") or "").strip()
    if explicit:
        return explicit
    spoken_name = str(info.get("speaker") or "").strip()
    for cid, label in cast_labels.items():
        if label and spoken_name and (label in spoken_name or spoken_name in label):
            return cid
    return spoken_name or "화자"


def _build_shots(clip: dict[str, Any], unit: dict[str, Any], dialogue_meta: dict[str, Any], audio_path: str) -> tuple[list[dict[str, Any]], dict[str, str]]:
    wanted = [str(c) for c in clip.get("cuts") or []]
    rows_by_cut = {str(r.get("cut")): r for r in unit.get("cuts") or []}
    missing = [cut for cut in wanted if cut not in rows_by_cut]
    if missing:
        raise ValueError(f"generation unit is missing board rows for {', '.join(missing)}")

    offset = float(clip.get("t0") or 0.0)
    duration = float(clip.get("duration_s") or 0.0)
    cast_labels = {str(cid): str(label) for cid, label, _desc in (clip.get("cast") or [])}
    labels = dict(cast_labels)
    shots: list[dict[str, Any]] = []
    seen_dialogue: set[str] = set()

    for index, cut in enumerate(wanted):
        row = rows_by_cut[cut]
        start = float(row.get("t_start") or 0.0) - offset
        end = float(row.get("t_end") or 0.0) - offset
        if index == len(wanted) - 1:
            if end > duration + 0.01:
                raise ValueError(f"{cut}: board interval extends past requested duration {duration}s")
            end = duration
        if start < -0.01 or end <= start:
            raise ValueError(f"{cut}: invalid local interval {start:.3f}-{end:.3f}s")

        dids: list[str] = []
        for did in _lines(row):
            if did in seen_dialogue:
                continue
            seen_dialogue.add(did)
            dids.append(did)
        characters = _ids(row.get("characters_visible"))
        segment: dict[str, Any] = {
            "seg": f"{cut}.b1",
            "t": [_number(start), _number(end)],
            "intensity": int(row.get("intensity") or 3),
            "characters": characters,
        }
        if dids:
            infos = [dialogue_meta.get(did) or {} for did in dids]
            speaker_keys = []
            for info in infos:
                key = _speaker_key(info if isinstance(info, dict) else {}, cast_labels)
                if key not in speaker_keys:
                    speaker_keys.append(key)
            first_info = infos[0] if infos and isinstance(infos[0], dict) else {}
            first_key = speaker_keys[0]
            for info, key in zip(infos, speaker_keys, strict=False):
                if not isinstance(info, dict):
                    continue
                label = str(info.get("speaker") or cast_labels.get(key) or key)
                labels.setdefault(key, label)
            segment.update({
                "dialogue": dids,
                "speaker": first_key,
                "speakers": speaker_keys,
                "onscreen": bool(first_info.get("onscreen")),
                "mode": "normal",
                "pauses": 0,
            })

        shot: dict[str, Any] = {
            "cut": cut,
            "t": [_number(start), _number(end)],
            "has_speech": bool(dids),
            "cut_audio_path": str(row.get("cut_audio_path") or audio_path),
            "characters_visible": characters,
            "segments": [segment],
        }
        if str(row.get("shot_size") or "").strip():
            shot["shot_size"] = str(row.get("shot_size")).strip()
        shots.append(shot)

    if shots:
        cursor = 0.0
        for shot in shots:
            left, right = map(float, shot["t"])
            if abs(left - cursor) > 0.001 or right <= left or right - duration > 0.001:
                raise ValueError(f"sidecar shots do not cover [0,{duration}] exactly")
            cursor = right
        if abs(cursor - duration) > 0.001:
            raise ValueError(f"sidecar shots end at {cursor}s, not requested duration {duration}s")
    return shots, labels


def build_sidecar(
    root: Path,
    clip: dict[str, Any],
    reference_ir: list[dict[str, Any]],
    qa_vpr: tuple[str, dict[str, Any]],
    unit: dict[str, Any],
) -> dict[str, Any]:
    """Build one production-compatible sidecar from shared scene compiler IR.

    ``qa_vpr`` is the ``(prompt_text, metadata)`` pair returned by the compact
    QA renderer; metadata may carry the structured ``dialogue`` facts used while
    compiling. The function raises ``ValueError`` for production-contract errors
    instead of silently degrading the emission.
    """
    root = Path(root)
    _qa_prompt, qa_meta = qa_vpr
    if not isinstance(qa_meta, dict):
        raise ValueError("qa_vpr metadata must be a dict")
    dialogue_meta = qa_meta.get("dialogue") or {}
    if not isinstance(dialogue_meta, dict):
        raise ValueError("qa_vpr dialogue metadata must be a dict")

    duration = float(clip.get("duration_s") or 0.0)
    if duration <= 0:
        raise ValueError(f"{clip.get('id', '<unknown>')}: duration_s must be positive")
    has_dialogue = bool(dialogue_meta)
    audio_path = str(clip.get("audio_path") or ("separate" if unit.get("kind") == "previs" else "native"))
    shots, labels = _build_shots(clip, unit, dialogue_meta, audio_path)

    if has_dialogue:
        screenplay = _current_pin(root, "SCR")
        if not screenplay:
            raise ValueError("dialogue production emission requires a ledger-current SCR screenplay pin")
    else:
        screenplay = _current_pin(root, "SCR")

    references: list[dict[str, Any]] = []
    voice_references: dict[str, dict[str, Any]] = dict(clip.get("voice_references") or {})
    for item in reference_ir:
        role = str(item.get("role") or "")
        if role in VOICE_ROLES:
            speaker = str(item.get("speaker") or item.get("subject") or "").strip()
            if speaker:
                voice_references[speaker] = {
                    "ref": item["asset"],
                    "kind": role,
                    "label": item["label"],
                    "slot_index": int(item.get("slot_index") or 0),
                    "imports": list(item.get("imports") or []),
                    "excludes": list(item.get("excludes") or []),
                    "sha256": item.get("sha256"),
                }
            continue
        if item.get("kind") not in REFERENCE_KINDS:
            continue
        ref = {
            "ref": item["asset"],
            "asset": item["asset"],
            "label": item["label"],
            "role": role,
            "imports": list(item.get("imports") or []),
            "excludes": list(item.get("excludes") or []),
            "slot_index": int(item.get("slot_index") or 0),
            "path": item.get("path"),
            "sha256": item.get("sha256"),
        }
        if item.get("design"):
            ref["design"] = item["design"]
        if item.get("subject"):
            ref["subject"] = item["subject"]
        references.append(ref)

    # Auto-bind any discovered character voice reference asset on disk for speaking characters
    if audio_path in ("native", "hybrid") and dialogue_meta:
        try:
            import voice_design_compiler as _vdc_spe  # noqa: PLC0415

            disc_v = _vdc_spe.discover_character_voice_assets(root)
            used_slots = {
                int(v.get("slot_index") or 0)
                for v in voice_references.values()
                if isinstance(v, dict)
            }
            next_slot = max(used_slots, default=0) + 1
            for _did, _dinfo in dialogue_meta.items():
                if not isinstance(_dinfo, dict):
                    continue
                _sid = str(_dinfo.get("speaker_id") or "").split("@", 1)[0].strip()
                if _sid and _sid not in voice_references and _sid in disc_v:
                    _vm = disc_v[_sid]
                    voice_references[_sid] = {
                        "ref": f"{_vm['ref_id']}@v1",
                        "kind": _vm["kind"],
                        "label": f"{labels.get(_sid) or _sid} voice",
                        "slot_index": next_slot,
                        "imports": ["audio_voice", "emotion", "tempo"],
                        "excludes": ["bgm", "background"],
                        "path": _vm["path"],
                        "sha256": _vm["sha256"],
                    }
                    next_slot += 1
        except Exception:
            pass

    target_model = str(clip.get("target_model") or clip.get("model") or "").strip()
    if not target_model:
        raise ValueError(f"{clip.get('id', '<unknown>')}: target_model is required")
    target_host = str(clip.get("target_host") or clip.get("host") or "").strip()
    prompt_card = str(clip.get("prompt_card") or target_model).strip()

    generation_mode = str(clip.get("generation_mode") or "").strip()
    if not generation_mode:
        generation_mode = "video_edit" if unit.get("kind") == "previs" else ("r2v" if references else "t2v")

    side: dict[str, Any] = {
        "id": clip["id"],
        "version": 1,
        "gen": clip.get("gen") or unit.get("gen"),
        "prompt_profile": "multishot_compact",
        "provider_dialect": None,
        "target_model": target_model,
        "target_host": target_host,
        "host": target_host,
        "prompt_card": prompt_card,
        "binding_syntax": clip.get("binding_syntax"),
        "generation_mode": generation_mode,
        "duration_s": duration,
        "global_offset_s": float(clip.get("t0") or 0.0),
        "aspect": clip.get("aspect"),
        "audio_path": audio_path,
        "non_silent_enforced": bool(clip.get("non_silent_enforced", False)),
        "prompt_language": "en",
        "dialogue_language": "ko",
        "block_markers": dict(qa_meta.get("block_markers") or {}),
        "fixed_block_hash": dict(qa_meta.get("fixed_block_hash") or {}),
        "labels": labels,
        "shots": shots,
        "references": references,
        "voice_references": voice_references,
        "diegetic_music": [],
    }
    if clip.get("preprod_mode") == "frame_driven":
        side["preprod_mode"] = "frame_driven"
    if clip.get("frame_refinement_note"):
        side["frame_refinement_note"] = clip["frame_refinement_note"]
    for _des101_key in ("acting_sub_beats", "facs_acting", "listener_reaction", "vocal_dynamics", "acting_restraints", "word_triggers", "shot_continuity_anchors", "core_mandate", "spatial_identity_lock"):
        if clip.get(_des101_key):
            side[_des101_key] = clip[_des101_key]
    if screenplay:
        side["screenplay"] = screenplay
    facts = _model_facts(root, target_model)
    if facts is not None:
        side["model_facts"] = facts

    baseline = _current_pin(root, "GEN-01")
    if baseline:
        versions = _load_artifacts(root).get("GEN-01") or []
        current = next((v for v in reversed(versions) if isinstance(v, dict) and v.get("status") == "current"), {})
        baseline_path = root / str(current.get("path") or "")
        try:
            baseline_data = json.loads(baseline_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            baseline_data = {}
        if isinstance(baseline_data, dict) and baseline_data.get("fixed_block_hash") == side["fixed_block_hash"]:
            side["fixed_block_baseline"] = baseline
    return side


def _current_record(root: Path, artifact: str) -> dict[str, Any] | None:
    versions = _load_artifacts(root).get(artifact) or []
    current = next((v for v in reversed(versions) if isinstance(v, dict) and v.get("status") == "current"), None)
    if not current:
        return None
    rel = str(current.get("path") or "")
    path = Path(root) / rel
    pin = f"{artifact}@v{current.get('version')}"
    if not rel or not path.is_file():
        raise ValueError(f"{pin}: registered file missing at {rel or '<missing>'}")
    if str(current.get("sha256") or "").lower() != _sha_file(path):
        raise ValueError(f"{pin}: registered bytes differ from {rel}")
    return current


def _design_pin(root: Path, material: str, section: str | None = None) -> str:
    current = _current_record(root, material)
    if not current:
        return material
    pin = f"{material}@v{current.get('version')}"
    return f"{pin}#{section}" if section else pin


def _squash(text: Any) -> str:
    return " ".join(str(text or "").split())


def _canonical_section(root: Path, artifact: str, section: str) -> str:
    current = _current_record(root, artifact)
    if not current:
        return ""
    path = Path(root) / str(current.get("path") or "")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    found = re.findall(rf"^##[ \t]+{re.escape(section)}[ \t]*\n(.*?)(?=^#{{1,2}}[ \t]|\Z)", text, re.M | re.S)
    return found[0].strip() if len(found) == 1 else ""


def _rights_fields(root: Path, design: str, role: str) -> dict[str, Any]:
    target = plan_base(design)
    key = f"REF-{target}-rights" if not target.startswith("REF-") else f"{target}-rights"
    pin = f"{key}@v{(current or {}).get('version')}" if (current := _current_record(root, key)) else None
    if pin:
        out = {"rights_ref": pin}
        if role in ("identity_ref", *VOICE_ROLES):
            out["consent_status"] = "granted"
        return out
    return {}


def _part_ids(value: Any) -> list[str]:
    out: list[str] = []
    for part in str(value or "").split(";"):
        part = part.strip()
        if part and not is_none(part) and part != "TBD":
            out.append(part)
    return out


def _unit_cuts(sidecar: dict[str, Any]) -> set[str]:
    return {
        str(shot.get("split_from") or shot.get("cut"))
        for shot in sidecar.get("shots") or []
        if isinstance(shot, dict) and shot.get("cut")
    }


def _ordered_materials(rows: list[dict[str, Any]], cuts: set[str]) -> tuple[list[str], list[str]]:
    needed: list[str] = []
    music: list[str] = []
    for row in rows:
        if row.get("cut") not in cuts:
            continue
        for column in MATERIAL_COLUMNS:
            for part in _part_ids(row.get(column)):
                key = plan_base(part)
                if key not in needed:
                    needed.append(key)
        for part in _part_ids(row.get("music")):
            key = plan_base(part)
            if key not in music:
                music.append(key)
    return needed, music


def _plan_base(value: Any) -> str:
    return plan_base(str(value or ""))


def _slot_index(item: dict[str, Any]) -> int:
    value = item.get("slot_index")
    if type(value) is not int or value < 1:
        raise ValueError(f"{item.get('asset') or item.get('artifact') or '<unknown>'}: slot_index must be a positive integer")
    return value


def _is_music_item(item: dict[str, Any]) -> bool:
    keys = [
        _plan_base(item.get("design")),
        _plan_base(item.get("subject")),
        _plan_base(item.get("artifact")),
    ]
    return any(key.startswith("MUS-") or key.startswith("REF-MUS-") for key in keys)


def _validate_reference_ir(reference_ir: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"images": 0, "videos": 0, "audio": 0}
    slots: dict[str, list[int]] = {"images": [], "videos": [], "audio": []}
    seen: dict[tuple[str, int], str] = {}
    for item in reference_ir:
        name = str(item.get("asset") or item.get("artifact") or "<unknown>")
        role = str(item.get("role") or "")
        modality = ROLE_MODALITY.get(role)
        if modality not in counts:
            raise ValueError(f"{name}: role {role!r} is outside the controlled reference role vocabulary")
        expected_kind = UPLOAD_KIND[modality]
        if item.get("kind") != expected_kind:
            raise ValueError(f"{name}: kind {item.get('kind')!r} does not match {role} modality {expected_kind!r}")
        if _is_music_item(item) and (role != "music_rhythm_ref" or "bgm" not in list(item.get("excludes") or [])):
            raise ValueError(f"{name}: music references are valid only as music_rhythm_ref with bgm excluded")
        slot = _slot_index(item)
        key = (modality, slot)
        if key in seen:
            raise ValueError(f"{name}: duplicate {modality} slot_index {slot} (already used by {seen[key]})")
        seen[key] = name
        slots[modality].append(slot)
        counts[modality] += 1
    for modality, values in slots.items():
        if sorted(values) != list(range(1, len(values) + 1)):
            raise ValueError(f"{modality} reference slots must be numbered 1..{len(values)} without gaps")
    return counts


def _assert_sidecar_matches_ir(reference_ir: list[dict[str, Any]], sidecar: dict[str, Any]) -> None:
    ir_plain = [item for item in reference_ir if item.get("role") not in VOICE_ROLES]
    ir_voice = [item for item in reference_ir if item.get("role") in VOICE_ROLES]
    side_plain = [
        ref for ref in sidecar.get("references") or []
        if isinstance(ref, dict) and ref.get("attach") not in PREDECESSOR_SLOT
    ]
    ir_assets = Counter(_plan_base(item.get("asset")) for item in ir_plain)
    side_assets = Counter(_plan_base(ref.get("ref")) for ref in side_plain)
    if ir_assets != side_assets:
        raise ValueError(f"sidecar references do not match reference IR: IR {sorted(ir_assets)} vs sidecar {sorted(side_assets)}")
    by_asset = {_plan_base(item.get("asset")): item for item in ir_plain}
    for ref in side_plain:
        item = by_asset.get(_plan_base(ref.get("ref")))
        if item is None:
            continue
        if (ref.get("role"), list(ref.get("imports") or []), list(ref.get("excludes") or []), ref.get("slot_index")) != (
            item.get("role"), list(item.get("imports") or []), list(item.get("excludes") or []), item.get("slot_index")
        ):
            raise ValueError(f"{item.get('asset')}: role/imports/excludes/slot differ between reference IR and sidecar")
    ir_voice_assets = Counter(_plan_base(item.get("asset")) for item in ir_voice)
    side_voice_assets = Counter(
        _plan_base(binding.get("ref"))
        for binding in (sidecar.get("voice_references") or {}).values()
        if isinstance(binding, dict) and binding.get("ref")
    )
    if ir_voice_assets != side_voice_assets:
        raise ValueError("voice_references do not match reference IR voice assets")


def _panel_key(item: dict[str, Any], expected: set[str]) -> str | None:
    candidates = [Path(str(item.get("path") or "")).stem, str(item.get("artifact") or "")]
    if candidates[-1].startswith("REF-"):
        candidates.append(candidates[-1][4:])
    return next((candidate for candidate in candidates if candidate in expected), None)


def build_refplan(
    root: Path,
    clip: dict[str, Any],
    reference_ir: list[dict[str, Any]],
    rows: list[dict[str, Any]],
    sidecar: dict[str, Any],
) -> dict[str, Any]:
    """Build one RP0-RP9 reference plan from the same IR as ``sidecar``.

    The builder never invents a reference. Every board material that is not in
    the IR receives an explicit text-anchor/model-native/not-applicable row,
    and every storyboard panel receives a reference/dropped/not-applicable
    decision. Inconsistent sidecar/IR input is a ``ValueError`` rather than a
    partial emission.
    """
    root = Path(root)
    if not isinstance(sidecar, dict):
        raise ValueError("sidecar must be a production sidecar dict")
    counts = _validate_reference_ir(reference_ir)
    _assert_sidecar_matches_ir(reference_ir, sidecar)

    elements: list[dict[str, Any]] = []
    upload_rows: list[dict[str, Any]] = []
    reference_items: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for item in reference_ir:
        role = str(item.get("role") or "")
        modality = ROLE_MODALITY[role]
        element = {
            "element": str(item.get("label") or item.get("asset")),
            "design": str(item.get("design") or item.get("subject") or item.get("artifact")),
            "delivery": "reference",
            "asset": str(item.get("asset")),
            "role": role,
            "slot_index": _slot_index(item),
            "imports": list(item.get("imports") or []),
            "excludes": list(item.get("excludes") or []),
            **_rights_fields(root, str(item.get("design") or item.get("artifact")), role),
        }
        if item.get("attach"):
            element["attach"] = item["attach"]
        elements.append(element)
        upload_rows.append({
            "slot_index": _slot_index(item),
            "kind": UPLOAD_KIND[modality],
            "asset": str(item.get("asset")),
            "role": role,
            "path": str(item.get("path") or ""),
        })
        reference_items.append((item, element))

    cuts = _unit_cuts(sidecar)
    scoped_rows = [row for row in rows if row.get("cut") in cuts]
    expected_panels: list[str] = []
    panel_rows: dict[str, dict[str, Any]] = {}
    for row in scoped_rows:
        if not str(row.get("panels") or "").strip() or is_none(str(row.get("panels") or "").strip()):
            continue
        for panel in panel_ids(row):
            if panel not in expected_panels:
                expected_panels.append(panel)
                panel_rows[panel] = row
    expected_panel_set = set(expected_panels)
    panel_items: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for item, element in reference_items:
        panel = _panel_key(item, expected_panel_set)
        if panel:
            panel_items[panel] = (item, element)
            row = panel_rows.get(panel) or {}
            element.update({
                "panel": panel,
                "cut": row.get("cut"),
                "t_start": float(row.get("t_start") or 0.0),
                "t_end": float(row.get("t_end") or 0.0),
            })

    has_motion_plate = any(item.get("role") == "camera_motion" for item in reference_ir)
    panel_plan: list[dict[str, Any]] = []
    for panel in expected_panels:
        row = panel_rows.get(panel) or {}
        entry: dict[str, Any] = {"panel": panel, "cut": row.get("cut")}
        if panel in panel_items:
            item, _element = panel_items[panel]
            entry.update({
                "decision": "reference",
                "asset": item.get("asset"),
                "reason": "selected in the shared reference IR as a storyboard framing guide",
            })
        elif has_motion_plate:
            entry.update({
                "decision": "not_applicable",
                "reason": "camera-motion plate carries the framing and motion guide for this previs unit",
            })
        else:
            entry.update({
                "decision": "dropped",
                "reason": "panel file is not selected as a reference asset in this packet",
            })
        panel_plan.append(entry)

    needed, music = _ordered_materials(rows, cuts)
    covered = {_plan_base(element.get("design")) for element in elements}
    covered |= {_plan_base(element.get("asset")) for element in elements}
    canonical_text = _squash(" ".join(
        [str(desc) for _cid, _label, desc in (clip.get("cast") or [])]
        + [str(lock) for lock in (clip.get("locks") or [])]
    ))
    audio_path = str(sidecar.get("audio_path") or "")

    for material in needed:
        if material in covered:
            continue
        prefix = material.split("-", 1)[0]
        section = CANONICAL_SECTION.get(prefix)
        delivery = "model_native"
        reason = "no registered REF asset; described in prompt IR"
        text_block = None
        if prefix in CANONICAL_SECTION:
            canonical = _canonical_section(root, material, section or "")
            if canonical and _squash(canonical) in canonical_text:
                delivery = "text_anchor"
                reason = f"canonical {section} sentence is carried verbatim in B3"
                text_block = "B3"
        elif prefix in ("VOC", "AMB", "SFX") or (prefix == "REF" and "voice" in material.lower()):
            if audio_path in ("separate", "silent"):
                delivery = "not_applicable"
                reason = f"audio_path={audio_path}: handled outside video generation"
            else:
                reason = "native audio path renders sound cues from B5/B6"
        elif prefix in ("ENV", "LGT"):
            reason = "atmosphere/lighting rendered natively from B1/B4/B5 description"
        element = {
            "element": material,
            "design": _design_pin(root, material, section),
            "delivery": delivery,
            "reason": reason,
        }
        if text_block:
            element["text_block"] = text_block
        elements.append(element)
        covered.add(material)

    for material in music:
        if material in covered:
            continue
        elements.append({
            "element": material,
            "design": _design_pin(root, material),
            "delivery": "not_applicable",
            "reason": "MUS is post_only and cannot enter generation",
        })
        covered.add(material)

    kind_order = {"video": 0, "image": 1, "audio": 2} if clip.get("unit_kind") == "previs" else {"image": 0, "video": 1, "audio": 2}
    uploads = sorted(upload_rows, key=lambda item: (kind_order.get(item["kind"], 99), item["slot_index"], item["asset"]))
    plan: dict[str, Any] = {
        "schema": "refplan-v1",
        "gen": sidecar.get("gen") or clip.get("gen"),
        "vpr": f"{clip.get('id')}@v1",
        "model": sidecar.get("target_model") or clip.get("target_model") or clip.get("model"),
        "mode": sidecar.get("generation_mode") or "r2v",
        "slot_budget": counts,
        "elements": elements,
        "uploads": uploads,
        "planner": {"emitter": "scene_production_emit", "version": 1},
    }
    if panel_plan:
        plan["panel_plan"] = panel_plan
    return plan


def artifact_model_name(model: str) -> str:
    """Filesystem-safe model component for artifact names; never alters the exact binding."""
    return re.sub(r"[\\/]+", "_", str(model or "").strip())


def _compact_seconds(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value or "0").strip() or "0"
    if number.is_integer():
        return str(int(number))
    return f"{number:.3f}".rstrip("0").rstrip(".")


def _runtime_seconds(root: Path) -> str:
    header = Path(root) / "04_board/index-header.json"
    if header.is_file():
        try:
            data = json.loads(header.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        if data.get("runtime_s") not in (None, ""):
            return _compact_seconds(data["runtime_s"])
    index = Path(root) / "04_board/index.csv"
    end = 0.0
    if index.is_file():
        import csv  # noqa: PLC0415
        with index.open(newline="", encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                try:
                    end = max(end, float(row.get("t_end") or 0.0))
                except (TypeError, ValueError):
                    continue
    return _compact_seconds(end)


def _project_relative(root: Path, value: Any, field: str) -> str:
    text = str(value or "").strip().replace("\\", "/")
    if not text:
        raise ValueError(f"batch packet is missing {field}")
    path = Path(text)
    if path.is_absolute():
        try:
            text = path.resolve().relative_to(Path(root).resolve()).as_posix()
        except (OSError, ValueError) as exc:
            raise ValueError(f"{field} must be project-local: {text}") from exc
    if text.startswith("../") or text == ".." or text.startswith("./") or any(part in ("", ".", "..") for part in text.split("/")):
        raise ValueError(f"{field} must be a normalized project-relative path: {text}")
    return text


def build_batch(root: Path, clips: list[dict[str, Any]], *, automatic_previs_gens: Iterable[str] = ()) -> dict[str, Any]:
    """Build the deterministic freeze input packet list for production clips.

    During the transitional freeze implementation previs ``PV-<cut>`` packets
    are synthesized from their motion bundles. Those ids are therefore excluded
    here even if a caller accidentally passes a corresponding clip; emitting
    both would make freeze reject the batch as a duplicate GEN.
    """
    root = Path(root)
    automatic = {str(gen) for gen in (automatic_previs_gens or [])}
    packets: list[dict[str, Any]] = []
    seen: set[str] = set()
    ordered = sorted(
        clips,
        key=lambda c: (
            float((c.get("production_sidecar") or {}).get("global_offset_s") or c.get("t0") or 0.0),
            str(c.get("id") or ""),
        ),
    )
    for clip in ordered:
        side = clip.get("production_sidecar")
        refplan = clip.get("production_refplan")
        if not isinstance(side, dict) or not isinstance(refplan, dict):
            raise ValueError(f"{clip.get('id', '<unknown>')}: incomplete production replacement set (sidecar/refplan missing)")
        gen = str(side.get("gen") or clip.get("gen") or "").strip()
        if not gen:
            raise ValueError(f"{clip.get('id', '<unknown>')}: production sidecar has no gen")
        clip_id = str(clip.get("id") or "").strip()
        model = str(side.get("target_model") or clip.get("target_model") or clip.get("model") or "").strip()
        host = str(side.get("target_host") or side.get("host") or clip.get("host") or "").strip()
        prompt_card = str(side.get("prompt_card") or clip.get("prompt_card") or model).strip()
        if not clip_id or not model or not host or not prompt_card:
            raise ValueError(f"{gen}: target_model, host, prompt_card and clip id are required for batch emission")
        if gen in automatic:
            continue
        if gen in seen:
            raise ValueError(f"{gen}: duplicate production batch packet")
        seen.add(gen)
        text = clip.get("text")
        if not isinstance(text, str) or not text:
            raise ValueError(f"{gen}: exact scene-card compiled text is required before batch emission")
        compiled_rel = f"06_prompt/{clip_id}.{artifact_model_name(model)}.compiled.txt"
        packet: dict[str, Any] = {
            "gen": gen,
            "prompt": f"06_prompt/{clip_id}.md",
            "map": f"06_prompt/{clip_id}.map.json",
            "refplan": f"06_prompt/{clip_id}.refplan.json",
            "compiled_txt": compiled_rel,
            "compiled_sha256": sha256(text.encode("utf-8")).hexdigest(),
            "target_model": model,
            "host": host,
            "prompt_card": prompt_card,
        }
        if clip.get("payload_json"):
            packet["payload_json"] = _project_relative(root, clip.get("payload_json"), "payload_json")
        packets.append(packet)
    first = packets[0] if packets else None
    if first:
        first_side = next(
            (c.get("production_sidecar") or {}) for c in ordered
            if str((c.get("production_sidecar") or {}).get("gen") or "") == first["gen"]
        )
        first_clip = next(c for c in ordered if str((c.get("production_sidecar") or {}).get("gen") or "") == first["gen"])
    else:
        first_clip = ordered[0] if ordered else {}
        first_side = first_clip.get("production_sidecar") or {}
    first_model = str(first_side.get("target_model") or first_clip.get("target_model") or first_clip.get("model") or "").strip()
    first_host = str(first_side.get("target_host") or first_side.get("host") or first_clip.get("host") or "").strip()
    batch: dict[str, Any] = {
        "batch_id": root.name,
        "index": "04_board/index.csv",
        "runtime_s": _runtime_seconds(root),
        "target_model": first["target_model"] if first else first_model,
        "target_host": first["host"] if first else first_host,
        "audio_path": first_side.get("audio_path") or "separate",
        "packets": packets,
    }
    return batch


def write_fixed_baseline(root: Path, fixed_block_hash: dict[str, str]) -> tuple[Path, str]:
    """Write the canonical GEN-01 baseline content without ledger registration.

    Registration is a ledger mutation and remains an explicit user/stage action.
    The returned action string is intended for compiler warnings so the required
    follow-up is visible instead of being silently assumed.
    """
    root = Path(root)
    out_dir = root / "06_prompt"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "GEN-01.json"
    payload = {"gen": "GEN-01", "fixed_block_hash": dict(fixed_block_hash)}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    action = "register 06_prompt/GEN-01.json as ledger artifact GEN-01 before QA4; the compiler did not register it"
    return path, action
