"""DES-60 P1: a previs_v2v cut is a standalone PV-<cut> GEN: frozen in the manifest, compiled to a Clip, mandatory for handoff."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts"),
                str(_ROOT / "video-production-skills"), str(_ROOT / "qa")]

from cp2.ledger import Ledger
from generation_manifest import GmfError, compile_state, freeze_gmf, verify_gmf
from previs_v2v import bundle as bundle_mod, gen_sidecar
from production.contracts import validate_state
from production.gmf import enforce_prepare, load_gmf
from production.handoff import build_handoff
from production.models import Binding, ContractError
from test_generation_manifest import add_join_columns, clean_batch, lay_out, shot, sha, write
from test_generation_manifest import project  # noqa: F401
from test_previs_p0_contract import _set_modes

CUT = "S01-C01"


def _prepare_previs(root, monkeypatch, *, with_bundle=True, bundle_clean=True):
    import project_pre_to_pro
    monkeypatch.setattr(project_pre_to_pro, "lint_project", lambda *a, **kw: [])
    _set_modes(root, "previs_v2v")
    add_join_columns(root, relation="time_elision", start="panel")
    code, result = project_pre_to_pro.project_pre_to_pro(root, force=True)
    assert code == 0, result
    if with_bundle:
        cd = root / "04_board" / "previs" / CUT
        cd.mkdir(parents=True)
        plate = cd / f"plate_{CUT}.mp4"
        plate.write_bytes(b"plate bytes")
        write(cd / "plate_meta.json", {"plate_sha256": sha(plate), "frames": 48, "fps": 24, "engine": "THREEJS"})
        prompt = cd / "v2v_prompt.txt"
        prompt.write_text("One line motion prompt.", encoding="utf-8")
        face = root / "REF-CHR-01-front.png"
        write(cd / "motion-bundle.json", {
            "format": "motion-bundle/1", "cut": CUT, "mode": "previs_v2v", "dropped": [], "panel_candidate": False,
            "motion": {"class": "M1", "plate": {"path": plate.name, "sha256": sha(plate), "engine": "THREEJS", "spec": "CAM-01@v1"}},
            "refs": [{"slot": 1, "role": "identity_ref", "asset": "REF-CHR-01-front@v1", "path": face.name, "sha256": sha(face),
                      "subject": "CHR-01", "imports": ["identity"], "excludes": ["costume"]}],
            "prompt": {"path": prompt.name, "sha256": hashlib.sha256(prompt.read_bytes()).hexdigest()}})
        Ledger.load(root).register(f"REF-{CUT}-plate", plate, 1, [])
    if bundle_clean:
        monkeypatch.setattr(bundle_mod, "check_bundle", lambda *a, **kw: [])
    return lay_out(root, [("GEN-02", [shot("S01-C02", 0, 2)], False, ())])


def test_sidecar_describes_plate_as_camera_motion_reference(project, monkeypatch):
    _prepare_previs(project, monkeypatch)
    built = gen_sidecar.build(project, CUT)
    refplan = json.loads((project / built["refplan_path"]).read_text())
    side = json.loads((project / built["map_path"]).read_text())
    assert built["gen"] == "PV-S01-C01" and built["duration_s"] == 2.0 and side["generation_mode"] == "video_edit"
    assert refplan["elements"][0]["role"] == "camera_motion" and refplan["elements"][0]["asset"] == "REF-S01-C01-plate@v1"
    assert refplan["elements"][0]["imports"] == ["camera_motion", "composition", "pose", "action"]
    assert refplan["elements"][0]["excludes"] == ["identity", "face", "costume", "color", "lighting", "background", "material", "text"]
    assert [a for a, _ in built["reference_assets"]] == ["REF-S01-C01-plate", "REF-CHR-01-front"]
    assert side["shots"][0]["segments"][0]["dialogue"] == ["D001"] and side["audio_path"] == "separate"
    assert side["previs_usage"] == "source_edit"


def test_sidecar_refuses_a_bundle_that_fails_qa4(project, monkeypatch):
    _prepare_previs(project, monkeypatch)
    monkeypatch.setattr(bundle_mod, "check_bundle", lambda *a, **kw: [{"code": "BN02", "message": "plate bytes differ"}])
    with pytest.raises(gen_sidecar.PrevisGenError, match="BN02"):
        gen_sidecar.build(project, CUT)
    assert not (project / "04_board/previs" / CUT / "gen-map.json").exists()


def test_freeze_refuses_a_previs_cut_without_bundle(project, monkeypatch):
    manifest = _prepare_previs(project, monkeypatch, with_bundle=False, bundle_clean=False)
    with pytest.raises(GmfError, match="previs cut S01-C01"):
        freeze_gmf(project, manifest, batch_check=clean_batch)
    assert not (project / "generation-manifest-v1.json").exists()


def test_freeze_rejects_a_duplicate_previs_gen_packet(project, monkeypatch):
    manifest = _prepare_previs(project, monkeypatch)
    built = gen_sidecar.build(project, CUT)
    plan = json.loads(manifest.read_text())
    plan["packets"].append({"map": built["map_path"], "prompt": built["vpr_path"], "refplan": built["refplan_path"]})
    write(manifest, plan)
    with pytest.raises(GmfError, match="duplicate GEN"):
        freeze_gmf(project, manifest, batch_check=clean_batch)
    assert not (project / "generation-manifest-v1.json").exists()


def test_freeze_adds_pv_gen_and_compile_makes_ordered_clips(project, monkeypatch):
    manifest = _prepare_previs(project, monkeypatch)
    freeze_gmf(project, manifest, batch_check=clean_batch)
    gmf = load_gmf(project)
    assert {g.gen for g in gmf.gens} == {"GEN-02", "PV-S01-C01"}
    pv = next(g for g in gmf.gens if g.gen == "PV-S01-C01")
    assert pv.generation_mode == "video_edit" and dict(pv.reference_assets)["REF-S01-C01-plate"]
    assert verify_gmf(project) == []
    state = compile_state(project)
    validate_state(state)
    assert [c.id for c in state.batch.clips] == ["PV-S01-C01", "GEN-02"] and state.batch.edit_order == ("PV-S01-C01", "GEN-02")
    clip = state.batch.clips[0]
    assert clip.provider_params["generation_mode"] == "video_edit" and clip.audio_path == "separate"
    assert clip.provider_params["previs_usage"] == "source_edit"
    assert "speech:D001" in clip.requirements and clip.has_speech and clip.duration_s == 2.0
    assert state.batch.joins[0].before == "PV-S01-C01" and state.batch.joins[0].relation == "time_elision"


def test_pv_clip_passes_the_guard_and_a_swapped_plate_does_not(project, monkeypatch):
    freeze_gmf(project, _prepare_previs(project, monkeypatch), batch_check=clean_batch)
    state = compile_state(project)
    clip = state.batch.clips[0]
    roles = {"REF-S01-C01-plate": ("camera_motion", "video"), "REF-CHR-01-front": ("identity_ref", "image")}
    bindings = tuple(Binding(pin=p, role=roles[p.id][0], modality=roles[p.id][1], imports=("x",), native_asset_id=p.id,
                             native_reference_id=p.id, ready=True) for p in clip.assets)
    enforce_prepare(state, clip, bindings, project)
    plate = next(b for b in bindings if b.role == "camera_motion")
    swapped = tuple(b if b is not plate else b.model_copy(update={"pin": b.pin.model_copy(update={"sha256": "0" * 64})}) for b in bindings)
    with pytest.raises(ContractError, match="undesigned_generation"):
        enforce_prepare(state, clip, swapped, project)


def test_handoff_requires_the_previs_clip(project, monkeypatch):
    freeze_gmf(project, _prepare_previs(project, monkeypatch), batch_check=clean_batch)
    state = compile_state(project)
    with pytest.raises(ContractError, match="PV-S01-C01"):
        build_handoff(state, None, "post", "rights", project)      # the previs clip can no longer be skipped
