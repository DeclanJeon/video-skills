"""DES-94 focused freeze bridge tests for canonical PV previs artifacts."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
    str(ROOT / "qa"),
]

import scene_prompt_compile as spc  # noqa: E402
from generation_manifest import freeze_gmf, verify_gmf  # noqa: E402
from previs_v2v import gen_sidecar  # noqa: E402
from test_des94_scene_emitter_freeze import (  # noqa: E402
    make_fixture,
    register_file,
    sha,
    write_coverage,
    write_ledger,
    write_previs_bundle,
)

CUT = "S01-C03"
GEN = f"PV-{CUT}"


def _compiled_project(root: Path) -> Path:
    artifacts = make_fixture(root)
    write_previs_bundle(root, artifacts)
    result = spc.compile_project(root)
    assert result["ok"], result
    register_file(artifacts, root, "GEN-01", "06_prompt/GEN-01.json")
    write_ledger(root, artifacts)
    result = spc.compile_project(root)
    assert result["ok"], result
    return artifacts


def test_canonical_validation_failure_does_not_partially_replace_legacy_copies(tmp_path):
    _compiled_project(tmp_path)
    compiled = tmp_path / f"06_prompt/{GEN}.hf_mult_motion_control.compiled.txt"
    compiled.unlink()
    legacy_map = tmp_path / f"04_board/previs/{CUT}/gen-map.json"
    legacy_refplan = tmp_path / f"04_board/previs/{CUT}/gen-refplan.json"
    legacy_map.unlink()
    legacy_refplan.unlink()

    with pytest.raises(gen_sidecar.PrevisGenError, match="compiled prompt bytes"):
        gen_sidecar.build(tmp_path, CUT)

    assert not legacy_map.exists()
    assert not legacy_refplan.exists()


def test_mismatched_legacy_copy_is_refused_without_overwrite(tmp_path):
    _compiled_project(tmp_path)
    legacy_map = tmp_path / f"04_board/previs/{CUT}/gen-map.json"
    legacy_map.write_bytes(b"tampered legacy copy")

    with pytest.raises(gen_sidecar.PrevisGenError, match="differs from the canonical"):
        gen_sidecar.build(tmp_path, CUT)

    assert legacy_map.read_bytes() == b"tampered legacy copy"


def test_verify_gmf_detects_drift_in_exact_canonical_compiled_prompt(tmp_path):
    artifacts = _compiled_project(tmp_path)
    write_coverage(tmp_path, artifacts)
    result = freeze_gmf(tmp_path, tmp_path / "06_prompt/batch.json")
    assert result["ok"]
    compiled = tmp_path / f"06_prompt/{GEN}.hf_mult_motion_control.compiled.txt"
    compiled.write_text(compiled.read_text(encoding="utf-8") + "\n drift\n", encoding="utf-8")

    problems = verify_gmf(tmp_path)

    assert any(GEN in problem and "compiled" in problem and "changed" in problem for problem in problems)


def test_tampered_canonical_refplan_is_rejected_against_bundle_ir(tmp_path):
    _compiled_project(tmp_path)
    refplan_path = tmp_path / f"06_prompt/{GEN}.refplan.json"
    refplan = json.loads(refplan_path.read_text(encoding="utf-8"))
    refplan["elements"] = [element for element in refplan["elements"] if element.get("design") != "LOC-02@v1"]
    refplan_path.write_text(json.dumps(refplan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-refplan.json").write_bytes(refplan_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="reference order"):
        gen_sidecar.build(tmp_path, CUT)


def test_semantic_rp_validation_still_rejects_panel_plan_drift(tmp_path):
    _compiled_project(tmp_path)
    refplan_path = tmp_path / f"06_prompt/{GEN}.refplan.json"
    refplan = json.loads(refplan_path.read_text(encoding="utf-8"))
    refplan["panel_plan"] = []
    refplan_path.write_text(json.dumps(refplan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-refplan.json").write_bytes(refplan_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="RP8"):
        gen_sidecar.build(tmp_path, CUT)


def test_consistent_reference_contract_drift_is_rejected_against_bundle_ir(tmp_path):
    _compiled_project(tmp_path)
    map_path = tmp_path / f"06_prompt/{GEN}.map.json"
    refplan_path = tmp_path / f"06_prompt/{GEN}.refplan.json"
    side = json.loads(map_path.read_text(encoding="utf-8"))
    refplan = json.loads(refplan_path.read_text(encoding="utf-8"))

    for ref in side["references"]:
        if ref.get("role") == "camera_motion":
            ref["imports"] = [item for item in ref["imports"] if item != "composition"]
    for element in refplan["elements"]:
        if element.get("role") == "camera_motion":
            element["imports"] = [item for item in element["imports"] if item != "composition"]

    map_path.write_text(json.dumps(side, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    refplan_path.write_text(json.dumps(refplan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(map_path.read_bytes())
    (tmp_path / f"04_board/previs/{CUT}/gen-refplan.json").write_bytes(refplan_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="reference contract"):
        gen_sidecar.build(tmp_path, CUT)


def test_unverified_guided_usage_in_a_tampered_sidecar_is_rejected(tmp_path):
    _compiled_project(tmp_path)
    sidecar_path = tmp_path / f"06_prompt/{GEN}.map.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["previs_usage"] = "motion_reference"
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="unsupported_unverified"):
        gen_sidecar.build(tmp_path, CUT)


def test_tampered_non_edit_target_model_is_rejected_at_freeze_bridge(tmp_path):
    _compiled_project(tmp_path)
    sidecar_path = tmp_path / f"06_prompt/{GEN}.map.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["target_model"] = "seedance_2_6_flash"
    sidecar["target_host"] = "newtake"
    sidecar["host"] = "newtake"
    sidecar["prompt_card"] = "seedance_2_6_flash"
    sidecar["model_binding"] = {
        "prompt_card": "seedance_2_6_flash",
        "host": "newtake",
        "target_model": "seedance_2_6_flash",
        "status": "unverified",
        "evidence": "references/model-cards/hosts.yaml",
    }
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())
    old_compiled = tmp_path / f"06_prompt/{GEN}.hf_mult_motion_control.compiled.txt"
    new_compiled = tmp_path / f"06_prompt/{GEN}.seedance_2_6_flash.compiled.txt"
    new_compiled.write_bytes(old_compiled.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="unsupported_unverified"):
        gen_sidecar.build(tmp_path, CUT)


def test_higgsfield_edit_model_on_an_unbound_host_is_rejected(tmp_path):
    _compiled_project(tmp_path)
    sidecar_path = tmp_path / f"06_prompt/{GEN}.map.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["target_host"] = "newtake"
    sidecar["host"] = "newtake"
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="unsupported_unverified"):
        gen_sidecar.build(tmp_path, CUT)


def test_native_generation_audio_in_a_tampered_previs_sidecar_is_rejected(tmp_path):
    _compiled_project(tmp_path)
    sidecar_path = tmp_path / f"06_prompt/{GEN}.map.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["audio_path"] = "native"
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="audio_path"):
        gen_sidecar.build(tmp_path, CUT)


def test_stale_source_edit_sidecar_is_rejected_after_board_usage_changes(tmp_path):
    _compiled_project(tmp_path)
    board_path = tmp_path / "04_board/index.csv"
    with board_path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
        fields = list(rows[0])
    if "previs_usage" not in fields:
        fields.append("previs_usage")
    for row in rows:
        if row["cut"] == CUT:
            row["previs_usage"] = "motion_reference"
    with board_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    with pytest.raises(gen_sidecar.PrevisGenError, match="previs_usage"):
        gen_sidecar.build(tmp_path, CUT)


def _tamper_target_model(root: Path, model: str, *, host: str = "higgsfield") -> None:
    sidecar_path = root / f"06_prompt/{GEN}.map.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["target_model"] = model
    sidecar["target_host"] = host
    sidecar["host"] = host
    sidecar["prompt_card"] = model
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())
    old_compiled = root / f"06_prompt/{GEN}.hf_mult_motion_control.compiled.txt"
    (root / f"06_prompt/{GEN}.{model}.compiled.txt").write_bytes(old_compiled.read_bytes())


def test_edit_model_without_an_image_reference_slot_cap_is_rejected_at_freeze_bridge(tmp_path):
    _compiled_project(tmp_path)
    _tamper_target_model(tmp_path, "videoshop_edit")

    with pytest.raises(gen_sidecar.PrevisGenError, match="image reference"):
        gen_sidecar.build(tmp_path, CUT)


def test_providerless_edit_model_has_no_host_binding_at_freeze_bridge(tmp_path):
    _compiled_project(tmp_path)
    _tamper_target_model(tmp_path, "kling3_0_motion_control")

    with pytest.raises(gen_sidecar.PrevisGenError, match="host binding"):
        gen_sidecar.build(tmp_path, CUT)


def test_tampered_lower_image_cap_is_rejected_at_freeze_bridge(tmp_path):
    _compiled_project(tmp_path)
    _tamper_target_model(tmp_path, "videoshop_relight")

    with pytest.raises(gen_sidecar.PrevisGenError, match="cap"):
        gen_sidecar.build(tmp_path, CUT)


def test_tampered_model_binding_evidence_is_rejected_at_freeze_bridge(tmp_path):
    _compiled_project(tmp_path)
    sidecar_path = tmp_path / f"06_prompt/{GEN}.map.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["model_binding"]["target_model"] = "hf_mult_motion_control_flash"
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="model_binding"):
        gen_sidecar.build(tmp_path, CUT)


def test_missing_host_capability_evidence_is_rejected_at_freeze_bridge(tmp_path):
    _compiled_project(tmp_path)
    sidecar_path = tmp_path / f"06_prompt/{GEN}.map.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar.pop("host_capability", None)
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="host_capability"):
        gen_sidecar.build(tmp_path, CUT)


def test_tampered_host_capability_evidence_is_rejected_at_freeze_bridge(tmp_path):
    _compiled_project(tmp_path)
    sidecar_path = tmp_path / f"06_prompt/{GEN}.map.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["host_capability"]["max_image_refs"] = 1
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="host_capability"):
        gen_sidecar.build(tmp_path, CUT)


def test_tampered_aspect_incompatible_with_host_capability_is_rejected(tmp_path, monkeypatch):
    import host_capabilities as hc
    real_resolve = hc.resolve_capability

    def known_aspect(host, target_model, rows=None):
        row = real_resolve(host, target_model, rows)
        if target_model == "hf_mult_motion_control":
            row["aspects"] = ["16:9"]
        return row

    monkeypatch.setattr(hc, "resolve_capability", known_aspect)
    _compiled_project(tmp_path)
    sidecar_path = tmp_path / f"06_prompt/{GEN}.map.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["aspect"] = "9:16"
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="aspect"):
        gen_sidecar.build(tmp_path, CUT)


def _inject_reference_into_canonical_pv(root: Path, artifacts: dict, *, kind: str) -> None:
    artifact = f"REF-{CUT}-tampered-{kind}"
    ext = "mp4" if kind == "video" else "mp3"
    rel = f"05_sheet/{artifact}.{ext}"
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"tampered {kind} bytes".encode())
    register_file(artifacts, root, artifact, rel)
    write_ledger(root, artifacts)

    role = "motion_ref" if kind == "video" else "audio_ref"
    slot = 2 if kind == "video" else 1
    imports = ["camera_motion", "action"] if kind == "video" else ["audio_voice"]
    excludes = ["identity"] if kind == "video" else ["bgm"]
    pin = f"{artifact}@v1"
    digest = sha(path)

    sidecar_path = root / f"06_prompt/{GEN}.map.json"
    refplan_path = root / f"06_prompt/{GEN}.refplan.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    refplan = json.loads(refplan_path.read_text(encoding="utf-8"))
    sidecar["references"].append({
        "ref": pin,
        "asset": pin,
        "label": f"tampered {kind}",
        "role": role,
        "imports": imports,
        "excludes": excludes,
        "slot_index": slot,
        "path": rel,
        "sha256": digest,
        "design": pin,
    })
    refplan["elements"].append({
        "element": f"tampered {kind}",
        "design": pin,
        "delivery": "reference",
        "asset": pin,
        "role": role,
        "slot_index": slot,
        "imports": imports,
        "excludes": excludes,
    })
    refplan["uploads"].append({
        "slot_index": slot,
        "kind": kind,
        "asset": pin,
        "role": role,
        "path": rel,
    })
    budget_key = "videos" if kind == "video" else "audio"
    refplan["slot_budget"][budget_key] += 1
    sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    refplan_path.write_text(json.dumps(refplan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / f"04_board/previs/{CUT}/gen-map.json").write_bytes(sidecar_path.read_bytes())
    (root / f"04_board/previs/{CUT}/gen-refplan.json").write_bytes(refplan_path.read_bytes())


def test_tampered_extra_video_reference_is_rejected_by_host_capability_at_freeze(tmp_path):
    artifacts = _compiled_project(tmp_path)
    _inject_reference_into_canonical_pv(tmp_path, artifacts, kind="video")

    with pytest.raises(gen_sidecar.PrevisGenError, match="video references exceed host capability cap 1"):
        gen_sidecar.build(tmp_path, CUT)


def test_tampered_audio_reference_is_rejected_by_host_capability_at_freeze(tmp_path):
    artifacts = _compiled_project(tmp_path)
    _inject_reference_into_canonical_pv(tmp_path, artifacts, kind="audio")

    with pytest.raises(gen_sidecar.PrevisGenError, match="audio references exceed host capability cap 0"):
        gen_sidecar.build(tmp_path, CUT)


def test_malformed_upload_entries_are_contract_errors_not_crashes(tmp_path):
    _compiled_project(tmp_path)
    refplan_path = tmp_path / f"06_prompt/{GEN}.refplan.json"
    refplan = json.loads(refplan_path.read_text(encoding="utf-8"))
    refplan["uploads"].append("malformed")
    refplan_path.write_text(json.dumps(refplan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-refplan.json").write_bytes(refplan_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="uploads entries"):
        gen_sidecar.build(tmp_path, CUT)


def test_reordered_reference_sequence_is_rejected_at_freeze(tmp_path):
    _compiled_project(tmp_path)
    map_path = tmp_path / f"06_prompt/{GEN}.map.json"
    refplan_path = tmp_path / f"06_prompt/{GEN}.refplan.json"
    side = json.loads(map_path.read_text(encoding="utf-8"))
    refplan = json.loads(refplan_path.read_text(encoding="utf-8"))

    def identity_first(rows, key):
        rows = list(rows)
        index = next(i for i, row in enumerate(rows) if row.get(key) == "identity_ref")
        row = rows.pop(index)
        return [row] + rows

    side["references"] = identity_first(side["references"], "role")
    refplan["elements"] = identity_first(refplan["elements"], "role")
    refplan["uploads"] = identity_first(refplan["uploads"], "role")
    map_path.write_text(json.dumps(side, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    refplan_path.write_text(json.dumps(refplan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (tmp_path / f"04_board/previs/{CUT}/gen-map.json").write_bytes(map_path.read_bytes())
    (tmp_path / f"04_board/previs/{CUT}/gen-refplan.json").write_bytes(refplan_path.read_bytes())

    with pytest.raises(gen_sidecar.PrevisGenError, match="reference order"):
        gen_sidecar.build(tmp_path, CUT)
