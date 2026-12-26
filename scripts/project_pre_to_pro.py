#!/usr/bin/env python3
"""Deterministic Pre -> Pro projection: ledger + board CSV/header -> production-input/coverage/source-map."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]

from cp2 import stage_gate  # noqa: E402
from cp2.ids import parse_ref  # noqa: E402
from cp2.ledger import Ledger, artifact_key  # noqa: E402
from index_lint import is_none, lint_project  # noqa: E402
from production.adapters import resolve_legacy  # noqa: E402
from production.files import verified_file  # noqa: E402
from production.models import ContractError, Pin, Requirement  # noqa: E402
from production.upstream import (  # noqa: E402
    Artifact,
    Asset,
    AssetUse,
    Board,
    Character,
    CoverageEnvelope,
    Cue,
    Panel,
    Project,
    Shot,
    Spatial,
    Speech,
    export_coverage,
)

DIALOGUE_RE = re.compile(r"\bD[0-9]{3}\b")
NARRATOR = "NAR"
_NAR_SPEAKER_RE = re.compile(r"^(?:nar|narrator|vo|voiceover|내레이션|나레이션|해설)(?:\b|\s*\(|$)", re.I)
CUT_REF_COLS = (
    "location",
    "wardrobe",
    "props",
    "camera",
    "lighting",
    "look",
    "vfx",
    "sheet",
    "voice_ref",
    "motion_ref",
    "mocap",
    "model_3d",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _split_refs(raw: str | None) -> list[str]:
    text = (raw or "").strip()
    if not text or is_none(text) or text == "TBD":
        return []
    out: list[str] = []
    for part in text.split(";"):
        tok = part.strip().split("(", 1)[0].strip()
        if tok and not is_none(tok) and tok != "TBD":
            out.append(tok)
    return out


def _bare_pin(ref: str) -> str:
    pin = parse_ref(ref)
    if pin.version is None:
        raise ValueError(f"Expected versioned pin: {ref}")
    return f"{artifact_key(ref)}@v{pin.version}"


def _resolve_pin(ledger_path: Path, _book: Ledger, bare: str) -> Pin:
    return resolve_legacy(ledger_path, bare)


def _resolve_pin_map(
    ledger_path: Path,
    book: Ledger,
    refs: list[str],
    assets: dict[str, Asset],
    artifacts: dict[str, Artifact],
) -> list[str]:
    ids: list[str] = []
    for ref in refs:
        bare = _bare_pin(ref)
        aid = artifact_key(bare)
        if aid not in assets:
            pin = _resolve_pin(ledger_path, book, bare)
            assets[aid] = Asset(
                id=pin.id,
                version=pin.version,
                path=pin.path,
                sha256=pin.sha256,
                status="available",
            )
            rec = book.resolve(bare) or {}
            deps = tuple(artifact_key(c) for c in rec.get("consumes", []))
            artifacts[aid] = Artifact(
                id=aid,
                type=parse_ref(aid).prefix.lower(),
                status="approved",
                dependencies=deps,
                asset_ids=(aid,),
            )
        ids.append(aid)
    return ids


def _expand_panels(raw: str, cut: str) -> list[str]:
    parts = [p.strip() for p in (raw or "").split(";") if p.strip()]
    return [f"{cut}-{p}" if p.startswith("P") and i else p for i, p in enumerate(parts)]


def _expand_beats(raw: str) -> tuple[str, ...]:
    parts = [p.strip() for p in (raw or "").split(";") if p.strip()]
    if not parts:
        return ()
    out: list[str] = []
    prefix = ""
    for p in parts:
        if "." in p:
            prefix = p.rsplit(".", 1)[0]
            out.append(p)
        elif prefix:
            out.append(f"{prefix}.{p}")
        else:
            out.append(p)
    return tuple(out)


def _previs_clip_record(root: Path, cut: str, render_mode: str) -> dict | None:
    """Hand the finished previs_v2v clip to production/post by manifest (DES-35 §10). A cut whose manifest is
    missing is recorded as pending, never as a clip: post must not guess at a file."""
    if render_mode != "previs_v2v":
        return None
    manifest_path = root / "04_board" / "previs" / cut / "previs-v2v-manifest.json"
    if not manifest_path.is_file():
        return {"status": "pending_previs_handoff", "manifest": None}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    out = (manifest.get("v2v") or {}).get("output") or {}
    clip = (manifest_path.parent / out["path"]) if out.get("path") else None
    rel = lambda path: path.relative_to(root).as_posix()  # noqa: E731
    ok = bool(clip and clip.is_file() and out.get("sha256") == sha256_file(clip))
    return {
        "status": "ready" if ok and (manifest.get("camera_qa") or {}).get("verdict") == "PASS" else "blocked",
        "manifest": rel(manifest_path), "manifest_sha256": sha256_file(manifest_path),
        "clip": rel(clip) if clip else None, "clip_sha256": out.get("sha256"), "clip_matches_manifest": ok,
        "camera_qa_verdict": (manifest.get("camera_qa") or {}).get("verdict"),
        "plate_engine": (manifest.get("plate") or {}).get("engine"),
        "plate_engine_fallback_from": (manifest.get("plate") or {}).get("engine_fallback_from"),
        "post_camera_fix": (manifest.get("v2v") or {}).get("post_camera_fix"),
        "fallback_from": manifest.get("fallback_from"), "audio_stripped": manifest.get("audio_stripped"),
        "limits": manifest.get("limits") or [],
    }


def _rough_runtime_seconds(raw: object, num_cuts: int) -> float:
    if isinstance(raw, (int, float)) and float(raw) > 0:
        return float(raw)
    text = str(raw or "").strip().lower()
    if ":" in text:
        parts = text.split(":")
        try:
            if len(parts) == 2:
                return float(parts[0]) * 60.0 + float(parts[1])
            if len(parts) == 3:
                return float(parts[0]) * 3600.0 + float(parts[1]) * 60.0 + float(parts[2])
        except ValueError:
            pass
    m = re.match(r"^(\d+(?:\.\d+)?)\s*s?$", text)
    if m and float(m.group(1)) > 0:
        return float(m.group(1))
    return float(max(num_cuts, 1) * 4.0)


def _row_dialogue_ids(row: dict, *, allow_dialogue_text_fallback: bool) -> list[str]:
    d_raw = (row.get("dialogue") or "").strip()
    if d_raw and not is_none(d_raw):
        return DIALOGUE_RE.findall(d_raw)
    if allow_dialogue_text_fallback:
        dt_raw = (row.get("dialogue_text") or "").strip()
        if dt_raw.startswith("{"):
            try:
                parsed = json.loads(dt_raw)
                if isinstance(parsed, dict):
                    return [str(k).strip() for k in parsed.keys() if DIALOGUE_RE.fullmatch(str(k).strip())]
            except ValueError:
                pass
    return []


def project_pre_to_pro(
    project_dir: Path,
    *,
    out_name: str = "production-input-v1.json",
    coverage_out_name: str = "production-coverage-v1.json",
    source_map_out_name: str = "production-source-map-v1.json",
    hybrid_manifest_path: Path | None = None,
    stage: str = "board",
    force: bool = False,
) -> tuple[int, dict]:
    root = project_dir.resolve(strict=True)
    ledger_path = root / "ledger.json"
    if not ledger_path.is_file():
        return 2, {"ok": False, "blockers": [{"code": "G0", "message": "ledger.json is missing"}]}

    raw_ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    if "production" in raw_ledger:
        return 2, {
            "ok": False,
            "blockers": [
                {
                    "code": "combined_ledger_production_namespace",
                    "message": "ledger.json contains production namespace; refusing pre->pro projection",
                }
            ],
        }

    if stage_gate.lock_enabled():
        # DES-36 B4: production input is only created for a complete, registered preproduction.
        verdict = stage_gate.evaluate(root)
        if not verdict["pre_complete"]:
            return 2, {
                "ok": False,
                "blockers": [{
                    "code": "pre_incomplete",
                    "message": "preproduction is not complete; production entry refused (DES-36 B4)",
                    "current": verdict["current"],
                    "entry_blockers": verdict["entry_blockers"],
                    "missing": verdict["stages"][verdict["current"]]["missing"] + verdict["stages"][verdict["current"]]["problems"]
                    if verdict["current"] else [],
                    "next_action": "python3 scripts/stage_bridge.py --project <ROOT> --plan --json",
                }],
            }
    else:
        print("warning: stage lock disabled (CP2_STAGE_LOCK=off)", file=sys.stderr)

    findings = lint_project(root, stage)
    if findings:
        return 2, {"ok": False, "blockers": findings}

    # DES-104 G0 gate: block production entry on missing speaking/reference episode assets (EA01/EA02)
    # or invalid voice design specs (VD01/VD04), and refresh compiled-voice-providers.json for Wave 2.
    des104_gates: dict[str, object] = {}
    if (root / "02_bible" / "bible-inventory.json").is_file():
        import episode_asset_audit as _eaa  # noqa: PLC0415

        ea_res = _eaa.reconcile_and_audit(root)
        des104_gates["episode_asset_audit"] = {
            "ok": ea_res["ok"],
            "inventory_count": ea_res.get("inventory_count", 0),
            "finding_count": ea_res.get("finding_count", 0),
        }
        if not ea_res["ok"]:
            return 2, {
                "ok": False,
                "blockers": [f for f in ea_res["findings"] if f.get("severity") == "error"],
            }
    voices_dir = root / "02_bible" / "voices"
    if voices_dir.is_dir() and any(voices_dir.glob("VOC-*.voice-design.json")):
        import voice_design_compiler as _vdc  # noqa: PLC0415

        vd_lint = _vdc.lint_project(root)
        if not vd_lint["ok"]:
            return 2, {
                "ok": False,
                "blockers": [f for f in vd_lint["findings"] if f.get("severity") == "error"],
            }
        vd_compiled = _vdc.compile_project(root, provider="all", write=True)
        des104_gates["compiled_voice_providers"] = {
            "path": "02_bible/voices/compiled-voice-providers.json",
            "voice_count": vd_compiled.get("voice_count", 0),
        }

    # Mandatory Preproduction Prompt Fidelity QA Gate (>= 95.0% scene reproduction, PQA01-PQA05):
    # Production entry is hard-blocked if compiled video prompts exist without a fresh >=95% QA pass.
    import prompt_fidelity_qa as _pqa  # noqa: PLC0415

    pqa_gate = _pqa.verify_gate(root, min_score=95.0)
    if pqa_gate.get("required"):
        des104_gates["prompt_fidelity_qa"] = {
            "ok": pqa_gate["ok"],
            "packet_count": pqa_gate.get("packet_count", 0),
            "min_score": pqa_gate.get("min_score", 95.0),
            "min_fidelity_score": pqa_gate.get("min_fidelity_score"),
            "avg_fidelity_score": pqa_gate.get("avg_fidelity_score"),
            "qa_round": pqa_gate.get("qa_round"),
        }
        if not pqa_gate["ok"]:
            return 2, {
                "ok": False,
                "blockers": pqa_gate["blockers"],
            }

    out_path = (root / out_name).resolve()
    cov_path = (root / coverage_out_name).resolve()
    map_path = (root / source_map_out_name).resolve()
    for p in (out_path, cov_path, map_path):
        if not p.is_relative_to(root):
            return 2, {"ok": False, "blockers": [{"code": "G0", "message": f"Output must stay inside project: {p}"}]}
        if p.exists() and not force:
            return 2, {"ok": False, "blockers": [{"code": "G0", "message": f"Output already exists (use --force): {p.name}"}]}

    board_dir = root / "04_board"
    header_path = board_dir / "index-header.json"
    index_path = board_dir / "index.csv"
    header = json.loads(header_path.read_text(encoding="utf-8"))
    with index_path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    book = Ledger.load(root)
    assets: dict[str, Asset] = {}
    artifacts: dict[str, Artifact] = {}

    # Resolve header singletons & lists
    for key in ("BRF", "BOR", "SYN", "PLT", "SCR", "DNT", "WLD", "SND"):
        if isinstance(header.get(key), str) and header[key].strip():
            _resolve_pin_map(ledger_path, book, [header[key]], assets, artifacts)
    look_ids = _resolve_pin_map(ledger_path, book, header.get("LOOK") or [], assets, artifacts)
    look_asset_id = look_ids[0] if look_ids else None
    synopsis_aid = artifact_key(header["SYN"]) if isinstance(header.get("SYN"), str) else None

    # Optional hybrid-still-manifest
    hm_path = hybrid_manifest_path or (root / "07_takes" / "hybrid_stills" / "hybrid-still-manifest.json")
    still_clips: dict[str, dict] = {}
    if hm_path.is_file():
        hm = json.loads(hm_path.read_text(encoding="utf-8"))
        for c in hm.get("clips", []):
            still_clips[c["cut"]] = c

    # Filter artifact dependencies to those present in artifacts map
    def _prune_deps() -> None:
        present = set(artifacts)
        for aid, art in list(artifacts.items()):
            kept = tuple(d for d in art.dependencies if d in present and d != aid)
            if kept != art.dependencies:
                artifacts[aid] = Artifact(
                    id=art.id,
                    type=art.type,
                    status=art.status,
                    dependencies=kept,
                    asset_ids=art.asset_ids,
                    required_asset_versions=art.required_asset_versions,
                )

    proj_audio_path = header.get("audio_path") or "native"
    preprod_mode = stage_gate.preprod_mode(root)
    is_frame_driven = preprod_mode == "frame_driven"
    anchor_stats = {"start_source_filled": 0, "end_state_filled": 0, "filled_cuts": []}
    acting_plan_auto_generated = False
    if rows:
        scr_text = ""
        scr_path_found: Path | None = None
        for _sub in ("01_story", "01_script"):
            _sd = root / _sub
            if _sd.is_dir():
                _cands = sorted(_sd.glob("SCR*.md"))
                if _cands:
                    scr_path_found = _cands[0]
                    scr_text = scr_path_found.read_text(encoding="utf-8", errors="ignore")
                    break
        _acting_plan = None
        _ap_path = root / "06_prompt" / "acting-plan-v1.json"
        if not _ap_path.is_file() and scr_path_found is not None and re.search(r"^\s*(?:-\s*)?D\d{3,}\s*:", scr_text, re.M):
            try:
                import acting_planner  # noqa: PLC0415

                _acting_plan = acting_planner.plan_project(root)
                _ap_path.parent.mkdir(parents=True, exist_ok=True)
                _ap_path.write_text(json.dumps(_acting_plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                acting_plan_auto_generated = True
            except Exception:
                _acting_plan = None
        elif _ap_path.is_file():
            try:
                _acting_plan = json.loads(_ap_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                _acting_plan = None
        if is_frame_driven:
            import rough_board_anchors  # noqa: PLC0415

            rows, anchor_stats = rough_board_anchors.derive_rough_board_anchors(
                rows, scr_text=scr_text, acting_plan=_acting_plan
            )
    rough_total_s = _rough_runtime_seconds(header.get("runtime_s"), len(rows)) if is_frame_driven else 0.0
    rough_step_s = round(rough_total_s / max(len(rows), 1), 3) if is_frame_driven else 0.0
    shots: list[Shot] = []
    panels: list[Panel] = []
    cues_by_id: dict[str, Cue] = {}
    deferred_cue_cuts: dict[str, list[str]] = defaultdict(list)
    native_prompt_cues: dict[str, list[str]] = defaultdict(list)
    deferred_narration_cuts: list[dict] = []
    non_packet_cuts: list[dict] = []
    characters: dict[str, Character] = {}
    dialogue_to_cuts: dict[str, list[str]] = defaultdict(list)
    cut_records: list[dict] = []
    projection_warnings: list[str] = []

    for row_idx, row in enumerate(rows, start=2):
        cut = row["cut"].strip()
        render_mode = (row.get("render_mode") or "").strip() or (
            "still_motion" if header.get("production_tier") == "silent_animatic" else "i2v"
        )
        raw_ts = (row.get("t_start") or "").strip()
        raw_te = (row.get("t_end") or "").strip()
        if raw_ts and raw_te:
            t_start = float(raw_ts)
            t_end = float(raw_te)
        elif is_frame_driven:
            idx0 = row_idx - 2
            t_start = round(idx0 * rough_step_s, 3)
            t_end = round((idx0 + 1) * rough_step_s, 3)
        else:
            t_start = float(row["t_start"])
            t_end = float(row["t_end"])
        if render_mode == "still_motion":
            raw_tier = header.get("production_tier")
            prod_tier = (raw_tier.strip().lower() if isinstance(raw_tier, str) else "") or "studio_full"
            if prod_tier not in ("hybrid_still_i2v", "silent_animatic"):
                return 2, {
                    "ok": False,
                    "blockers": [
                        {
                            "code": "IX12",
                            "target": f"{cut}.render_mode",
                            "message": (
                                f"production_tier='{prod_tier}' forbids still_motion cut '{cut}': "
                                "still_motion cuts are rejected outside hybrid_still_i2v/silent_animatic "
                                "(use R-STILLS/R-WEBTOON-SHORTS for still-based storytelling, or explicit hybrid_still_i2v tier)"
                            ),
                        }
                    ],
                }
            non_packet_cuts.append({"cut": cut, "render_mode": render_mode, "still_motion_clip": still_clips.get(cut)})
            cut_records.append({
                "cut": cut,
                "row_number": row_idx,
                "t_start": t_start,
                "t_end": t_end,
                "render_mode": render_mode,
                "dialogue": [],
                "still_motion_clip": still_clips.get(cut),
            })
            continue
        # DES-60: a previs_v2v cut is an ordinary cut for coverage (shots, panels, dialogue, cues). Only its
        # generation differs: it becomes a standalone PV-<cut> GEN at freeze time, never part of a multi-cut packet.
        previs_clip = _previs_clip_record(root, cut, render_mode)
        raw_cut_audio = (row.get("cut_audio_path") or "").strip()
        cut_audio_path = (
            raw_cut_audio
            if raw_cut_audio in ("native", "separate", "silent")
            else ("separate" if proj_audio_path == "separate" else "native")
        )
        d_ids = _row_dialogue_ids(row, allow_dialogue_text_fallback=is_frame_driven)
        sp_on_raw = _split_refs(row.get("speakers_onscreen"))
        sp_off_raw = _split_refs(row.get("speakers_offscreen"))
        is_pure_nar_cut = bool(
            d_ids
            and not sp_on_raw
            and sp_off_raw
            and all(_NAR_SPEAKER_RE.match(r) for r in sp_off_raw)
        )
        # Support mixed cuts (onscreen character line + NAR narration line in the same cut)
        nar_d_ids_here: list[str] = []
        prod_d_ids: list[str] = []
        if is_pure_nar_cut:
            nar_d_ids_here = list(d_ids)
        elif d_ids and any(_NAR_SPEAKER_RE.match(r) for r in sp_off_raw):
            dtext_map: dict[str, str] = {}
            dt_raw = (row.get("dialogue_text") or "").strip()
            if dt_raw.startswith("{"):
                try:
                    parsed_dt = json.loads(dt_raw)
                    if isinstance(parsed_dt, dict):
                        dtext_map = {str(k): str(v) for k, v in parsed_dt.items()}
                except ValueError:
                    pass
            for did in d_ids:
                val = dtext_map.get(did, "").strip()
                if val and _NAR_SPEAKER_RE.match(val):
                    nar_d_ids_here.append(did)
                else:
                    prod_d_ids.append(did)
        else:
            prod_d_ids = d_ids
        if nar_d_ids_here:
            deferred_narration_cuts.append({
                "cut": cut,
                "t_start": t_start,
                "t_end": t_end,
                "dialogue": nar_d_ids_here,
                "voice_ref": (row.get("voice_ref") or "").strip() or None,
            })
        for d in prod_d_ids:
            dialogue_to_cuts[d].append(cut)

        voice_refs = _split_refs(row.get("voice"))
        voice_aids = _resolve_pin_map(ledger_path, book, voice_refs, assets, artifacts)
        voice_aid = voice_aids[0] if voice_aids else None
        speeches = tuple(Speech(id=d, voice_artifact_id=voice_aid) for d in prod_d_ids)

        # Characters
        chr_refs = (
            _split_refs(row.get("characters_visible"))
            + _split_refs(row.get("speakers_onscreen"))
            # NAR/NARRATOR/내레이션/해설 is the reserved voice-only speaker (DES-03): no CHR record.
            + [r for r in _split_refs(row.get("speakers_offscreen")) if not _NAR_SPEAKER_RE.match(r)]
        )
        chr_aids = list(dict.fromkeys(_resolve_pin_map(ledger_path, book, chr_refs, assets, artifacts)))

        # Voice reference pins (REF-CHR-*-voice / REF-CHR-*-speech-video / REF-NAR-voice)
        vref_refs = _split_refs(row.get("voice_ref"))
        vref_aids = _resolve_pin_map(ledger_path, book, vref_refs, assets, artifacts)
        for cid in chr_aids:
            existing = characters.get(cid)
            v_sample = next(
                (v for v in vref_aids if v.startswith(f"REF-{cid}-voice") or v.startswith(f"REF-{cid}-extracted-voice")),
                existing.voice_reference_asset_id if existing else None,
            )
            v_video = next((v for v in vref_aids if v.startswith(f"REF-{cid}-speech-video")), existing.speech_video_reference_asset_id if existing else None)
            characters[cid] = Character(
                id=cid,
                identity_sheet_asset_id=cid,
                ssot_artifact_id=cid,
                voice_reference_asset_id=v_sample,
                speech_video_reference_asset_id=v_video,
            )

        # Audio cues (DES-76: unregistered AMB/SFX tokens pass through as native_prompt_cues for model synthesis)
        shot_cue_ids: list[str] = []
        for col, kind, ustage, deferred in (
            ("ambience", "ambience", "generation_input", False),
            ("sfx", "sfx", "generation_input", False),
            ("music", "bgm", "post_only", True),
        ):
            refs = _split_refs(row.get(col))
            resolvable_refs: list[str] = []
            for r in refs:
                if not deferred:
                    if "@" not in r:
                        native_prompt_cues[cut].append(f"{col}:{r}")
                        continue
                    try:
                        if book.resolve(_bare_pin(r)) is None:
                            native_prompt_cues[cut].append(f"{col}:{r}")
                            continue
                    except Exception:
                        native_prompt_cues[cut].append(f"{col}:{r}")
                        continue
                resolvable_refs.append(r)
            aids = _resolve_pin_map(ledger_path, book, resolvable_refs, assets, artifacts)
            for aid in aids:
                shot_cue_ids.append(aid)
                if deferred and cut not in deferred_cue_cuts[aid]:
                    deferred_cue_cuts[aid].append(cut)
                if aid not in cues_by_id:
                    cues_by_id[aid] = Cue(
                        id=aid,
                        asset_id=aid,
                        shot_id=cut,
                        start_s=t_start,
                        end_s=t_end,
                        cue_kind=kind,
                        use_stage=ustage,
                        post_deferred=deferred,
                    )

        # Other cut-level assets
        shot_asset_ids: list[str] = []
        for col in CUT_REF_COLS:
            col_refs = _split_refs(row.get(col))
            if col in ("motion_ref", "mocap", "model_3d"):
                # Guard optional DES-82 columns when a cell holds a raw file path or unregistered token
                resolvable: list[str] = []
                for cr in col_refs:
                    if "@" not in cr:
                        if cr.strip().lower() not in ("", "none"):
                            projection_warnings.append(f"{cut}.{col}: unpinned token {cr!r} skipped (missing @version)")
                        continue
                    try:
                        if book.resolve(_bare_pin(cr)) is None:
                            projection_warnings.append(f"{cut}.{col}: pin {cr!r} not found in ledger.json; skipped")
                            continue
                    except Exception as exc:
                        projection_warnings.append(f"{cut}.{col}: failed to resolve {cr!r} ({exc}); skipped")
                        continue
                    resolvable.append(cr)
                col_refs = resolvable
            aids = _resolve_pin_map(ledger_path, book, col_refs, assets, artifacts)
            for aid in aids:
                if col == "voice_ref" and aid.startswith("REF-CHR-"):
                    continue
                shot_asset_ids.append(aid)
        if not chr_aids and not shot_asset_ids and look_asset_id:
            shot_asset_ids.append(look_asset_id)

        shots.append(
            Shot(
                id=cut,
                speech=speeches,
                audio_cue_ids=tuple(dict.fromkeys(shot_cue_ids)),
                asset_ids=tuple(dict.fromkeys(shot_asset_ids)),
                character_ids=tuple(chr_aids),
                spatial=Spatial(),
                start_s=t_start,
                end_s=t_end,
                audio_path=cut_audio_path,
                has_speech=bool(prod_d_ids),
            )
        )

        # Panels
        beat_ids = _expand_beats(row.get("beats", ""))
        panel_ids = _expand_panels(row.get("panels", ""), cut)
        if not panel_ids and is_frame_driven:
            panel_ids = [f"{cut}-P1"]
        for pid in panel_ids:
            panels.append(Panel(id=pid, shot_id=cut, beat_ids=beat_ids))

        cut_rec: dict = {
            "cut": cut,
            "row_number": row_idx,
            "t_start": t_start,
            "t_end": t_end,
            "render_mode": render_mode,
            "dialogue": d_ids,
            "still_motion_clip": still_clips.get(cut),
            **({"previs_clip": previs_clip} if previs_clip else {}),
        }
        if is_frame_driven:
            cut_rec["panel_scale"] = (row.get("panel_scale") or "").strip()
            cut_rec["start_source"] = (row.get("start_source") or "").strip()
            cut_rec["end_state"] = (row.get("end_state") or "").strip()
            if cut_rec["start_source"] == "prev_tail" and cut_records:
                cut_rec["chain_predecessor"] = cut_records[-1]["cut"]
                cut_rec["join_relation"] = (row.get("join_relation") or "").strip() or "continuous_action"
        cut_records.append(cut_rec)

    _prune_deps()
    has_lcut = any(len(cuts) > 1 for cuts in dialogue_to_cuts.values())

    base_project = Project(
        shots=tuple(shots),
        storyboard=Board(panels=tuple(panels), synopsis_artifact_id=synopsis_aid),
        characters=tuple(characters.values()),
        artifacts=tuple(artifacts.values()),
        audio_cues=tuple(cues_by_id.values()),
        asset_registry=tuple(assets.values()),
        look_asset_id=look_asset_id,
    )

    try:
        if not has_lcut:
            projection_mode = "project"
            out_path.write_text(base_project.model_dump_json(indent=2) + "\n", encoding="utf-8")
            exported = export_coverage(out_path)
        else:
            projection_mode = "coverage_envelope_lcut"
            # Build temporary Project to derive non-speech requirements, asset_uses, and deferred_post_cues cleanly
            tmp_proj = Project(
                shots=tuple(Shot(**{**s.model_dump(), "speech": ()}) for s in shots),
                storyboard=base_project.storyboard,
                characters=base_project.characters,
                artifacts=base_project.artifacts,
                audio_cues=base_project.audio_cues,
                asset_registry=base_project.asset_registry,
                look_asset_id=base_project.look_asset_id,
            )
            tmp_path = root / f".tmp-{out_name}"
            try:
                tmp_path.write_text(tmp_proj.model_dump_json(), encoding="utf-8")
                tmp_cov = export_coverage(tmp_path)
            finally:
                tmp_path.unlink(missing_ok=True)

            reqs = list(tmp_cov.requirements)
            for shot in shots:
                shot_panels = tuple(p.id for p in panels if p.shot_id == shot.id)
                for sp in shot.speech:
                    is_cross = len(dialogue_to_cuts[sp.id]) > 1
                    rid = f"speech:{shot.id}:{sp.id}" if is_cross else f"speech:{sp.id}"
                    loc = (
                        f"04_board/index.csv#cut={shot.id};dialogue={sp.id};L-cut;range={shot.start_s}-{shot.end_s}"
                        if is_cross
                        else f"shots/{shot.id}/speech/{sp.id}"
                    )
                    reqs.append(Requirement(id=rid, shot=shot.id, panels=shot_panels, modality="audio", locator=loc))
            envelope_in = CoverageEnvelope(
                requirements=tuple(reqs),
                asset_uses=tmp_cov.asset_uses,
                deferred_post_cues=tmp_cov.deferred_post_cues,
            )
            out_path.write_text(envelope_in.model_dump_json(indent=2) + "\n", encoding="utf-8")
            exported = export_coverage(out_path)

        rel_origin_path = out_path.relative_to(root).as_posix()
        assert exported.origin is not None
        normalized_origin = Pin(
            id=exported.origin.id,
            version=exported.origin.version,
            sha256=exported.origin.sha256,
            path=rel_origin_path,
        )
        final_cov = CoverageEnvelope(
            requirements=exported.requirements,
            asset_uses=exported.asset_uses,
            origin=normalized_origin,
            deferred_post_cues=exported.deferred_post_cues,
        )
        cov_path.write_text(final_cov.model_dump_json(indent=2) + "\n", encoding="utf-8")
    except ContractError as exc:
        out_path.unlink(missing_ok=True)
        cov_path.unlink(missing_ok=True)
        return 2, {"ok": False, "blockers": [{"code": exc.code, "message": exc.detail}]}

    input_hashes = {
        "ledger.json": sha256_file(ledger_path),
        "04_board/index-header.json": sha256_file(header_path),
        "04_board/index.csv": sha256_file(index_path),
    }
    if isinstance(header.get("SCR"), str) and artifact_key(header["SCR"]) in assets:
        scr_rel = assets[artifact_key(header["SCR"])].path
        input_hashes["SCR"] = {"pin": header["SCR"], "path": scr_rel, "sha256": assets[artifact_key(header["SCR"])].sha256}
    hybrid_manifest = root / "07_takes/hybrid_stills/hybrid-still-manifest.json"
    if hybrid_manifest.is_file():
        input_hashes["07_takes/hybrid_stills/hybrid-still-manifest.json"] = sha256_file(hybrid_manifest)
    previs_dir = root / "04_board/previs"
    if previs_dir.is_dir():
        for pm in sorted(previs_dir.rglob("previs-v2v-manifest.json")):
            rel_pm = pm.relative_to(root).as_posix()
            input_hashes[rel_pm] = sha256_file(pm)

    gpr_path = root / "00_brief/GPR.json"
    gpr_data = {}
    gpr_delivery = {}
    if gpr_path.is_file():
        try:
            gpr_data = json.loads(gpr_path.read_text(encoding="utf-8")) or {}
            gpr_delivery = gpr_data.get("delivery") or {}
        except (OSError, json.JSONDecodeError):
            gpr_data = {}
            gpr_delivery = {}
    from genre_crosswalk import resolve_genre_context  # noqa: E402
    genre_context = resolve_genre_context(gpr_data) if gpr_data else None

    nar_cfg = header.get("narration") if isinstance(header.get("narration"), dict) else {}
    nar_segments: list[dict] = []
    for row_idx, row in enumerate(rows):
        offscreen = (row.get("speakers_offscreen") or "").upper()
        onscreen = (row.get("speakers_onscreen") or "").upper()
        voice_col = (row.get("voice") or "").upper()
        if "NAR" in offscreen or "NAR" in onscreen or "REF-NAR" in voice_col:
            raw_ts = (row.get("t_start") or "").strip()
            raw_te = (row.get("t_end") or "").strip()
            ts_val = float(raw_ts) if raw_ts else round(row_idx * rough_step_s, 3)
            te_val = float(raw_te) if raw_te else round((row_idx + 1) * rough_step_s, 3)
            nar_segments.append({
                "cut": row["cut"].strip(),
                "t_start": ts_val,
                "t_end": te_val,
                "dialogue": (row.get("dialogue") or "").strip(),
                "voice_ref": (row.get("voice_ref") or "").strip() or None,
            })
    preserve_chr_voice = bool(nar_cfg.get("preserve_character_voice") or nar_cfg.get("voice_clone_required"))
    assembled_np_path = root / "06_prompt/narration-plan-v1.json"
    assembled_nar_segs: list[dict] = []
    if assembled_np_path.is_file():
        try:
            assembled_nar = json.loads(assembled_np_path.read_text(encoding="utf-8")) or {}
            if isinstance(assembled_nar.get("segments"), list):
                assembled_nar_segs = list(assembled_nar["segments"])
        except (OSError, json.JSONDecodeError):
            pass
    merged_nar_segments = assembled_nar_segs if assembled_nar_segs else nar_segments
    narration_plan = {
        "format": "narration-plan/1",
        "design_stage": "preproduction",
        "execution_stage": "production",
        "mix_stage": "postproduction",
        "default_tts_backend": "fish-audio" if preserve_chr_voice else str(nar_cfg.get("backend") or "typecast"),
        "voice_clone_backend": "fish-audio",
        "fallback": "video_model_native",
        "preserve_character_voice": preserve_chr_voice,
        "voice_id": nar_cfg.get("voice_id"),
        "voice_source": nar_cfg.get("voice_source"),
        "segments": merged_nar_segments,
    }

    optional_compiles: dict[str, str] = {}
    for rel_opt in (
        "00_brief/direction-brief.json",
        "04_board/direction/sonic-dramaturgy-compile.json",
        "02_bible/ANIM2D_BIBLE.json",
        "02_bible/LOOKDEV.json",
    ):
        opt_p = root / rel_opt
        if opt_p.is_file():
            optional_compiles[rel_opt] = sha256_file(opt_p)
    prompt_dir = root / "06_prompt"
    if prompt_dir.is_dir():
        for msc_p in sorted(prompt_dir.glob("MSC-*.compile.json")):
            optional_compiles[msc_p.relative_to(root).as_posix()] = sha256_file(msc_p)

    # DES-94 W21: read-only previs reuse candidate scan at production entry (never auto-approves).
    previs_reuse_candidates: list[dict] = []
    if (root / "04_board" / "previs").is_dir():
        import previs_reuse_bridge  # noqa: PLC0415
        previs_reuse_candidates = previs_reuse_bridge.scan_previs_reuse_candidates(root)

    source_map = {
        "schema_version": 1,
        "preprod_mode": preprod_mode,
        "projection_mode": projection_mode,
        "production_tier": header.get("production_tier") or "studio_full",
        "audio_path": proj_audio_path,
        "hybrid_strategy": header.get("hybrid_strategy"),
        "delivery_aspect": header.get("delivery_aspect") or gpr_delivery.get("delivery_aspect"),
        "vertical_mode": header.get("vertical_mode") or gpr_delivery.get("vertical_mode"),
        "genre_context": genre_context,
        "narration_plan": narration_plan,
        "optional_compiles": optional_compiles,
        "warnings": projection_warnings,
        "source_map_is_not_rights_or_creative_approval": True,
        "previs_reuse_candidates": previs_reuse_candidates,
        # DES-37: projects with generation prompts must freeze a manifest before any generation call,
        # even if `generation_manifest.py freeze` is skipped; production prepare then fails with gmf_missing.
        "gmf_required": any((root / "06_prompt").rglob("VPR*.md")) if (root / "06_prompt").is_dir() else False,
        "input_hashes": input_hashes,
        "output_hashes": {
            out_path.relative_to(root).as_posix(): sha256_file(out_path),
            cov_path.relative_to(root).as_posix(): sha256_file(cov_path),
        },
        "cuts": cut_records,
        "non_packet_cuts": non_packet_cuts,
        "deferred_cue_cuts": dict(deferred_cue_cuts),
        "native_prompt_cues": dict(native_prompt_cues),
        "deferred_narration_cuts": deferred_narration_cuts,
        "deferred_post_cues": [c.model_dump(mode="json") for c in final_cov.deferred_post_cues],
        **({"des104_gates": des104_gates} if des104_gates else {}),
    }
    chaining_edges = [
        {"before": c["chain_predecessor"], "after": c["cut"], "start_source": "prev_tail", "relation": c.get("join_relation", "continuous_action")}
        for c in cut_records if c.get("chain_predecessor")
    ]
    keyframe_locked_cuts = [
        c["cut"] for c in cut_records
        if str(c.get("start_source") or "").strip().lower() in ("ref_frame", "panel", "flf2v")
    ]
    source_map["selective_frame_chaining"] = {
        "preprod_mode": preprod_mode,
        "keyframe_locked_cuts": keyframe_locked_cuts,
        "chaining_edges": chaining_edges,
        "acting_plan_auto_generated": acting_plan_auto_generated,
        "frame_lock_gate": "production/frame_lock.py (FD01-FD04 enforced on locked frames)",
    }
    if is_frame_driven:
        source_map["frame_driven_workflow"] = {
            "loop": ["lock_start_end_frames", "refine_and_compile_prompt", "generate_and_qa5"],
            "immutable_locks": ["dialogue_text", "characters_visible", "props", "end_state"],
            "refinable_fields": ["camera", "blocking", "lighting", "motion_bridge", "frame_refinement_note"],
            "auto_derived_anchors": anchor_stats,
            "acting_plan_auto_generated": acting_plan_auto_generated,
            "chaining_edges": chaining_edges,
            "frame_lock_gate": "production/frame_lock.py (FD01-FD04 enforced in prepare_request)",
        }
    map_path.write_text(json.dumps(source_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return 0, {
        "ok": True,
        "preprod_mode": preprod_mode,
        "projection_mode": projection_mode,
        "production_input": str(out_path),
        "production_coverage": str(cov_path),
        "source_map": str(map_path),
        "requirement_count": len(final_cov.requirements),
        "asset_use_count": len(final_cov.asset_uses),
        "deferred_post_cue_count": len(final_cov.deferred_post_cues),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--out", default="production-input-v1.json")
    parser.add_argument("--coverage-out", default="production-coverage-v1.json")
    parser.add_argument("--source-map-out", default="production-source-map-v1.json")
    parser.add_argument("--hybrid-manifest", type=Path, default=None)
    parser.add_argument("--stage", choices=("board", "sheet", "prompt"), default="board")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    code, result = project_pre_to_pro(
        args.project,
        out_name=args.out,
        coverage_out_name=args.coverage_out,
        source_map_out_name=args.source_map_out,
        hybrid_manifest_path=args.hybrid_manifest,
        stage=args.stage,
        force=args.force,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else result)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
