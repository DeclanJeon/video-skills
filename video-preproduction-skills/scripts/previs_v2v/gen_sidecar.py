"""Standalone previs GEN (DES-60 §4.2): turn a QA4-clean motion bundle into the sidecar + reference plan
that `generation_manifest` freezes as ``PV-<cut>``.

Pure with respect to providers: reads the bundle and ledger, writes two JSON files next to the bundle.
A cut whose bundle does not pass BN01-BN12 never gets a GEN, so no paid call can be prepared for it.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from previs_v2v import bundle as bundle_mod

PLATE_ROLE = "camera_motion"
GEN_PREFIX = "PV-"
_DIALOGUE = re.compile(r"\bD[0-9]{3}\b")


class PrevisGenError(ValueError):
    def __init__(self, cut: str, findings: list[dict]):
        self.cut, self.findings = cut, findings
        super().__init__(f"previs cut {cut}: " + "; ".join(f"{f['code']} {f['message']}" for f in findings[:4]))


def gen_id(cut: str) -> str:
    return f"{GEN_PREFIX}{cut}"


def _artifact_model_name(model: str) -> str:
    return re.sub(r"[\\/]+", "_", str(model or "").strip())


def _board_row(project: Path, cut: str) -> dict:
    with (project / "04_board" / "index.csv").open(newline="", encoding="utf-8-sig") as stream:
        row = next((r for r in csv.DictReader(stream) if (r.get("cut") or "").strip() == cut), None)
    if row is None:
        raise PrevisGenError(cut, [{"code": "BN01", "message": "cut is not on the board"}])
    return row


def _current_ref(book, artifact: str) -> str:
    versions = book.artifacts.get(artifact) or []
    if not versions or versions[-1]["status"] != "current":
        raise PrevisGenError(artifact, [{"code": "BN03", "message": f"{artifact} is not a current registered asset "
                                         "(the director registers the plate candidate first)"}])
    return f"{artifact}@v{versions[-1]['version']}"


def build(project: Path, cut: str) -> dict:
    """Write ``gen-map.json`` / ``gen-refplan.json`` for the cut and return what the manifest freeze needs."""
    from cp2.ledger import Ledger  # noqa: PLC0415

    project = Path(project)
    findings = bundle_mod.check_bundle(project, cut)
    if findings:
        raise PrevisGenError(cut, findings)
    cd = project / "04_board" / "previs" / cut
    data = json.loads((cd / bundle_mod.BUNDLE_NAME).read_text(encoding="utf-8"))
    meta = json.loads((cd / "plate_meta.json").read_text(encoding="utf-8"))
    frames, fps = meta.get("frames"), meta.get("fps")
    if not frames or not fps:
        raise PrevisGenError(cut, [{"code": "BN02", "message": "plate_meta.json lacks frames/fps"}])
    duration = round(frames / fps, 6)
    book = Ledger.load(project)
    plate_asset = _current_ref(book, f"REF-{cut}-plate")
    plate_rec = book.resolve(plate_asset)
    if plate_rec["sha256"] != data["motion"]["plate"]["sha256"]:
        raise PrevisGenError(cut, [{"code": "BN02", "message": "registered plate bytes differ from the bundle plate"}])

    gen = gen_id(cut)
    canonical_map = project / "06_prompt" / f"{gen}.map.json"
    canonical_refplan = project / "06_prompt" / f"{gen}.refplan.json"
    if canonical_map.is_file() or canonical_refplan.is_file():
        if not canonical_map.is_file() or not canonical_refplan.is_file():
            raise PrevisGenError(cut, [{"code": "BN01", "message": "canonical PV map/refplan replacement set is incomplete"}])
        side = json.loads(canonical_map.read_text(encoding="utf-8"))
        refplan = json.loads(canonical_refplan.read_text(encoding="utf-8"))
        legacy_map, legacy_refplan = cd / "gen-map.json", cd / "gen-refplan.json"
        for legacy, canonical in ((legacy_map, canonical_map), (legacy_refplan, canonical_refplan)):
            if legacy.is_file() and legacy.read_bytes() != canonical.read_bytes():
                raise PrevisGenError(cut, [{"code": "BN12", "message": f"{legacy.name} differs from the canonical 06_prompt artifact"}])
        problems = []
        if side.get("gen") != gen or refplan.get("gen") != gen:
            problems.append({"code": "BN01", "message": "canonical PV artifacts are for a different GEN"})
        if side.get("previs_bundle") != f"04_board/previs/{cut}/{bundle_mod.BUNDLE_NAME}":
            problems.append({"code": "BN01", "message": "canonical PV sidecar points at a different motion bundle"})
        if abs(float(side.get("duration_s") or 0.0) - duration) > 0.001:
            problems.append({"code": "BN02", "message": "canonical PV duration differs from plate_meta"})
        usage = str(side.get("previs_usage") or "source_edit").strip()
        board_usage = str((_board_row(project, cut).get("previs_usage") or "source_edit")).strip() or "source_edit"
        if board_usage != usage:
            problems.append({"code": "BN01", "message": f"canonical PV previs_usage={usage} is stale for board previs_usage={board_usage}"})
        target_model = str(side.get("target_model") or "").strip()
        host = str(side.get("target_host") or side.get("host") or "").strip()
        prompt_card = str(side.get("prompt_card") or "").strip()
        if not target_model or not host or not prompt_card:
            problems.append({"code": "BN01", "message": "canonical PV sidecar lacks target_model/host/prompt_card"})
        if target_model:
            try:
                import model_cards as mc  # noqa: PLC0415
                import model_bindings as mb  # noqa: PLC0415

                binding = side.get("model_binding")
                if not isinstance(binding, dict):
                    problems.append({"code": "BN01", "message": "canonical PV sidecar lacks model_binding evidence"})
                else:
                    try:
                        expected_binding = mb.resolve_binding(prompt_card, host)
                        for key in ("prompt_card", "host", "target_model", "status", "evidence"):
                            if binding.get(key) != expected_binding.get(key):
                                problems.append({"code": "BN01", "message": f"canonical PV model_binding {key} differs from references/model-bindings.yaml"})
                        if binding.get("target_model") != target_model or binding.get("host") != host or binding.get("prompt_card") != prompt_card:
                            problems.append({"code": "BN01", "message": "canonical PV model_binding does not match target_model/host/prompt_card"})
                        if binding.get("status") == "unsupported":
                            problems.append({"code": "BN01", "message": "canonical PV model_binding is marked unsupported"})
                    except KeyError as exc:
                        problems.append({"code": "BN01", "message": f"unsupported_unverified: {exc.args[0]}"})
                card = mc.resolve(target_model, host=host or None)
                family = mc.load_families().get(card["family"]) or {}
                profile = family.get("edit_prompt_profile") if usage == "source_edit" else family.get("previs_profile")
                if not profile:
                    problems.append({"code": "BN01", "message": f"unsupported_unverified: {usage} previs routing is not verified for family {card['family']}"})
                provider_host = str(card.get("provider") or "").strip().lower()
                bound_host = str(card.get("host") or "").strip() or provider_host
                if not bound_host or host != bound_host:
                    problems.append({"code": "BN01", "message": f"unsupported_unverified: no verified host binding for {target_model} on {host}"})
                roles = (card.get("spec") or {}).get("roles") or {}
                if not (roles.get("video_references") or {}).get("max"):
                    problems.append({"code": "BN01", "message": f"unsupported_no_video: {target_model} has no video reference slot for a previs plate"})
                image_cap = (roles.get("image_references") or {}).get("max")
                image_count = sum(1 for item in refplan.get("uploads") or [] if item.get("kind") == "image")
                if not image_cap:
                    problems.append({"code": "BN01", "message": f"unsupported_unverified: {target_model} has no verified image reference slot cap for a previs edit"})
                elif image_count > int(image_cap):
                    problems.append({"code": "BN01", "message": f"{image_count} image references exceed {target_model} cap {image_cap}"})
            except KeyError as exc:
                problems.append({"code": "BN01", "message": str(exc.args[0])})
        compiled_rel = f"06_prompt/{gen}.{_artifact_model_name(target_model)}.compiled.txt" if target_model else ""
        if not compiled_rel or not (project / compiled_rel).is_file():
            problems.append({"code": "BN01", "message": "canonical PV exact compiled prompt bytes are missing"})
        vpr_rel = f"06_prompt/{gen}.md"
        if not (project / vpr_rel).is_file():
            problems.append({"code": "BN01", "message": "canonical PV QA prompt is missing"})
        if usage != "source_edit":
            problems.append({"code": "BN01", "message": f"unsupported_unverified: canonical PV previs_usage={usage}"})
        if side.get("generation_mode") != "video_edit":
            problems.append({"code": "BN01", "message": "canonical PV generation_mode must be video_edit"})
        if side.get("audio_path") != "separate":
            problems.append({"code": "BN01", "message": "canonical PV audio_path must be separate"})
        reference_assets: list[tuple[str, str]] = []
        if not problems:
            import refplan_check  # noqa: PLC0415

            rp_findings = refplan_check.check_refplan(
                refplan,
                side,
                [_board_row(project, cut)],
                project=project,
                prompt=(project / vpr_rel).read_text(encoding="utf-8"),
            )
            problems.extend({"code": finding["code"], "message": finding["message"]}
                            for finding in rp_findings if finding.get("severity") == "error")
        if not problems:
            for element in refplan.get("elements") or []:
                if element.get("delivery") != "reference":
                    continue
                rec = book.resolve(str(element.get("asset") or ""))
                if not rec or rec.get("status") != "current":
                    problems.append({"code": "BN03", "message": f"{element.get('asset')} is not a current registered asset"})
                    continue
                reference_assets.append((str(element.get("asset") or "").split("@", 1)[0], rec["sha256"]))
        if problems:
            raise PrevisGenError(cut, problems)
        for legacy, canonical in ((legacy_map, canonical_map), (legacy_refplan, canonical_refplan)):
            legacy.write_bytes(canonical.read_bytes())
        return {"gen": gen, "cut": cut, "duration_s": duration, "audio_path": side.get("audio_path") or "separate",
                "vpr_path": vpr_rel, "map_path": canonical_map.relative_to(project).as_posix(),
                "refplan_path": canonical_refplan.relative_to(project).as_posix(),
                "compiled_path": compiled_rel, "target_model": target_model, "host": host, "prompt_card": prompt_card,
                "reference_assets": reference_assets}

    row = _board_row(project, cut)
    dialogue = _DIALOGUE.findall(row.get("dialogue") or "")
    cut_audio = (row.get("cut_audio_path") or "").strip()
    cut_audio = cut_audio if cut_audio in ("separate", "silent") else "separate"   # generated audio is always stripped
    shot: dict = {"cut": cut, "cut_audio_path": cut_audio, "has_speech": bool(dialogue), "t": [0, duration],
                  "segments": [{"seg": f"{cut}.b1", "t": [0, duration], "dialogue": dialogue, "speaker": "", "onscreen": True}]
                  if dialogue else []}
    if cut_audio == "silent":
        basis = (row.get("silent_basis") or "").strip()
        if basis:
            shot["silent_basis"] = basis
        else:
            shot["cut_audio_path"] = "separate"
    side_refs: list[dict] = []
    elements: list[dict] = []
    uploads: list[dict] = []
    vid_idx = 1
    img_idx = 0
    aud_idx = 0
    plate_imports = ["camera_motion", "composition", "pose", "action"]
    plate_excludes = ["identity", "face", "costume", "color", "lighting", "background", "material", "text"]
    elements.append({
        "element": "previs plate",
        "design": f"CAM@{data['motion']['plate'].get('spec', '')}",
        "delivery": "reference",
        "asset": plate_asset,
        "role": PLATE_ROLE,
        "slot_index": vid_idx,
        "imports": plate_imports,
        "excludes": plate_excludes,
    })
    uploads.append({"asset": plate_asset, "kind": "video", "path": plate_rec["path"], "role": PLATE_ROLE, "slot_index": vid_idx})
    side_refs.append({
        "ref": plate_asset,
        "asset": plate_asset,
        "role": PLATE_ROLE,
        "slot_index": vid_idx,
        "imports": plate_imports,
        "excludes": plate_excludes,
    })
    delivered_panel_assets: dict[str, str] = {}
    for ref in data["refs"]:
        r_role = str(ref.get("role") or "identity_ref")
        if r_role in ("voice_sample", "audio_ref", "music_rhythm_ref"):
            aud_idx += 1
            sidx = aud_idx
            r_kind = "audio"
        elif r_role in ("camera_motion", "motion_ref", "speech_video"):
            vid_idx += 1
            sidx = vid_idx
            r_kind = "video"
        else:
            img_idx += 1
            sidx = img_idx
            r_kind = "image"
        r_asset = ref["asset"]
        r_imports = ref.get("imports", [])
        r_excludes = ref.get("excludes", [])
        elements.append({
            "element": r_role,
            "design": ref.get("subject") or "",
            "delivery": "reference",
            "asset": r_asset,
            "role": r_role,
            "slot_index": sidx,
            "imports": r_imports,
            "excludes": r_excludes,
        })
        if r_role in ("start_continuity", "storyboard_ref", "first_frame", "last_frame", "keyframe_ref"):
            panel_key = str(ref.get("panel") or "").strip()
            if panel_key:
                delivered_panel_assets[panel_key] = r_asset
        r_rec = book.resolve(r_asset)
        uploads.append({"asset": r_asset, "kind": r_kind, "path": r_rec["path"] if r_rec else "", "role": r_role, "slot_index": sidx})
        side_refs.append({
            "ref": r_asset,
            "asset": r_asset,
            "role": r_role,
            "slot_index": sidx,
            "imports": r_imports,
            "excludes": r_excludes,
        })
    raw_panels = [p.strip() for p in (row.get("panels") or "").split(";") if p.strip() and not p.strip().lower().startswith(("none", "n/a", "-"))]
    panel_plan = [
        {"panel": p, "decision": "reference", "asset": delivered_panel_assets[p], "reason": "delivered in previs motion bundle"}
        if p in delivered_panel_assets
        else {"panel": p, "decision": "not_applicable", "reason": "framing locked by previs_v2v plate and motion bundle"}
        for p in raw_panels
    ]
    side = {"gen": gen_id(cut), "audio_path": "separate", "hybrid_strategy": None, "shots": [shot], "references": side_refs,
            "duration_s": duration, "generation_mode": "video_edit", "previs_usage": "source_edit",
            "previs_bundle": f"04_board/previs/{cut}/{bundle_mod.BUNDLE_NAME}", "motion_class": data["motion"].get("class")}
    refplan = {
        "gen": gen_id(cut), "vpr": "v2v_prompt@v1", "model": data.get("model") or "", "mode": "video_edit",
        "elements": elements, "uploads": uploads, "panel_plan": panel_plan,
        "slot_budget": {"images": img_idx, "videos": vid_idx, "audio": aud_idx},
    }
    map_path, refplan_path = cd / "gen-map.json", cd / "gen-refplan.json"
    map_path.write_text(json.dumps(side, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    refplan_path.write_text(json.dumps(refplan, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"gen": gen_id(cut), "cut": cut, "duration_s": duration, "audio_path": "separate",
            "vpr_path": f"04_board/previs/{cut}/{data['prompt']['path']}",
            "map_path": map_path.relative_to(project).as_posix(),
            "refplan_path": refplan_path.relative_to(project).as_posix(),
            "reference_assets": [(plate_asset.split("@", 1)[0], plate_rec["sha256"]),
                                 *[(r["asset"].split("@", 1)[0], r["sha256"]) for r in data["refs"]]]}
