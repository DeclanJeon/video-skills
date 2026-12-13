"""DES-60 P5 vertical slice: nobody asks for previs. The planner decides, the director applies, the bundle is built,
the cut is frozen as PV-<cut>, compiled into a production clip, prepared under the GMF guard and submitted through a
non-gflow host adapter whose envelope production audits. No provider, credit or network is used."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts"), str(_ROOT / "video-production-skills"),
                str(_ROOT / "video-preproduction-skills" / "tests"), str(_ROOT / "qa")]

import apply_previs_plan  # noqa: E402
import project_pre_to_pro  # noqa: E402
import stage_bridge  # noqa: E402
from cp2.ledger import Ledger  # noqa: E402
from generation_manifest import compile_state, freeze_gmf  # noqa: E402
from previs_v2v import pipeline  # noqa: E402
from previs_v2v.hosts.fake import FakeAdapter  # noqa: E402
from production.adapters import audit_native  # noqa: E402
from production.approval import clip_configuration_hash, requested_audio  # noqa: E402
from production.bindings import prepare_request  # noqa: E402
from production.models import (  # noqa: E402
    ApprovedConfig, Authority, Binding, Capability, ContractError, ModeReferenceCap, ModeReferenceCaps, Pin,
)
from test_generation_manifest import add_join_columns, clean_batch, lay_out, project, shot, write  # noqa: E402,F401
from test_previs_pipeline_bundle import Fake  # noqa: E402

CUT = "S01-C01"
SPEC = {"fps": 24, "resolution": [1280, 720], "shots": [{"id": CUT, "duration_frames": 120, "camera": {
    "keyframes": [{"frame": 0, "position": [0, -6, 1.6], "target": [0, 0, 1]}, {"frame": 119, "position": [0, -3, 1.6], "target": [0, 0, 1]}],
    "interpolation": "linear", "lens_mm": 35}}]}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@pytest.fixture
def slice_project(project, monkeypatch):
    monkeypatch.setattr(project_pre_to_pro, "lint_project", lambda *a, **kw: [])
    monkeypatch.setenv("CP2_CREDIT_GATE", "off")
    forge = project / "plateforge"
    forge.write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setenv("PLATEFORGE_BIN", str(forge))
    board = project / "04_board"
    (board / "previs" / "specs").mkdir(parents=True)
    (board / "previs" / "intent").mkdir(parents=True)
    # board: C01 is a 5 s cut, no previs requested anywhere; the cinematographer already confirmed CAM-01@v1.
    idx = board / "index.csv"
    with idx.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0])
    for extra in ("render_mode", "previs_ref"):
        if extra not in fields:
            fields.append(extra)
    rows[0].update(t_start="0", t_end="5", render_mode="i2v", previs_ref="CAM-01@v1")
    rows[1].update(t_start="5", t_end="7", render_mode="i2v", previs_ref="")
    with idx.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    header = json.loads((board / "index-header.json").read_text())
    header.update(aspect="16:9", fps=24, production_tier="studio_full", previs_host="fake")
    (board / "index-header.json").write_text(json.dumps(header))
    (board / "previs" / "specs" / "CAM-01@v1.json").write_text(json.dumps(SPEC))
    (board / "previs" / "intent" / f"{CUT}.json").write_text(json.dumps({
        "format": "previs-intent/1", "cut": CUT, "narrative_role": "hook", "camera": {"move": "dolly", "magnitude": "large"}}))
    book = Ledger.load(project)
    panel = project / "REF-S01-C01-panel.png"
    panel.write_bytes(b"PNG-panel")
    book.register("REF-S01-C01-panel", panel, 1, [])
    elements = [{"element": "panel", "design": "LOC-01@v1", "delivery": "reference", "asset": "REF-S01-C01-panel@v1", "role": "start_continuity",
                 "imports": ["layout"], "excludes": ["background"]},
                {"element": "face", "design": "CHR-01@v1", "delivery": "reference", "asset": "REF-CHR-01-front@v1", "role": "identity_ref",
                 "imports": ["identity"], "excludes": ["costume"]}]
    write(project / "06_prompt/previs.refplan.json", {"gen": "GEN-01", "elements": elements})
    cd = board / "previs" / CUT
    cd.mkdir(parents=True)
    write(cd / "bundle-input.json", {"cut": CUT, "gen": "GEN-01", "refplan": "06_prompt/previs.refplan.json",
          "subjects": [{"id": "CHR-01", "name": "the hero", "facing": "to the right", "action": "walks left to right"}],
          "appearance": "plain coat", "risk": [], "accepted_risk": None})
    return project


def _run(project, stage, fake, adapter):
    return pipeline.run_cut(project, CUT, stage=stage, runners=pipeline.Runners(run=fake.run), now=lambda: 1000.0,
                            sleeper=lambda s: None, adapter=adapter)


def test_unrequested_previs_flows_from_plan_to_an_audited_prepared_request(slice_project):
    project = slice_project
    # 1. the planner proposes previs from structured data alone; the bridge only reports, the board is untouched
    plan = stage_bridge._previs_plan(project)
    assert plan["needs_action"] == [CUT] and plan["cuts"][0]["verdict"] == "recommended"
    assert "previs_v2v" not in (project / "04_board/index.csv").read_text()
    # 2. the director applies it (dry-run first, then write)
    assert apply_previs_plan.apply(project)["applied"] is False
    assert apply_previs_plan.apply(project, write=True)["applied"] is True
    # 3. plate and bundle (real bundle lint) through the host adapter contract
    host, fake = FakeAdapter(), Fake()
    assert _run(project, "plate", fake, host)["status"] == "ok"
    bundle = _run(project, "bundle", fake, host)
    assert bundle["status"] == "ok", bundle
    cd = project / "04_board" / "previs" / CUT
    plate = next(cd.glob("plate_*.mp4"))
    Ledger.load(project).register(f"REF-{CUT}-plate", plate, 1, [])          # director registers the plate candidate
    # 4. paid-stage guard in front of the adapter, then submit through a non-gflow host
    submitted = _run(project, "v2v", fake, host)
    assert submitted["status"] == "ok" and len(host.submitted) == 1
    rec = json.loads((cd / "v2v_result.json").read_text())
    assert rec["host"] == "fake" and not any(c[0] == "gflow" for c in fake.calls)
    # 5. projection -> freeze (PV GEN) -> compile (Clip)
    add_join_columns(project, relation="time_elision", start="panel")
    code, result = project_pre_to_pro.project_pre_to_pro(project, force=True)
    assert code == 0, result
    manifest = lay_out(project, [("GEN-02", [shot("S01-C02", 0, 2)], False, ())])
    freeze_gmf(project, manifest, batch_check=clean_batch)
    state = compile_state(project)
    pv = next(c for c in state.batch.clips if c.id == f"PV-{CUT}")
    assert pv.provider_params["generation_mode"] == "video_edit" and "speech:D001" in pv.requirements
    # 6. production prepare under the GMF guard, with the plate as camera_motion video
    ev = Pin(id="cap.txt", version="1", sha256=hashlib.sha256(b"fixture").hexdigest(), path="cap.txt")
    (project / "cap.txt").write_bytes(b"fixture")
    cap = Capability(account="a", model="fake-model", transport="offline", mode="video_edit", observed_mode="video_edit",
                     roles=("camera_motion", "identity_ref", "start_continuity"), modalities=("video", "image"),
                     max_references=4, max_active=1, durations=(pv.duration_s,), width=1280, height=720, audio=False, evidence=ev,
                     mode_reference_caps=ModeReferenceCaps(video_edit=ModeReferenceCap(images=3, videos=1)))
    cfg = ApprovedConfig(clip_id=pv.id, scope_revision=state.batch.scope_revision, coverage_hash=state.coverage_source.sha256,
                         clip_hash=clip_configuration_hash(pv), duration_s=pv.duration_s, width=1280, height=720,
                         audio_requested=requested_audio(state, pv.id))
    auth = Authority(id="AP-VID", clips=(pv.id,), allowed_hashes=tuple(p.sha256 for p in (pv.prompt, *pv.assets)), configurations=(cfg,),
                     account="a", model="fake-model", transport="offline", mode="video_edit", upload=True, generation=True, evidence=ev)
    roles = {"REF-S01-C01-plate": ("camera_motion", "video"), "REF-S01-C01-panel": ("start_continuity", "image"),
             "REF-CHR-01-front": ("identity_ref", "image")}
    bindings = tuple(Binding(pin=p, role=roles[p.id][0], modality=roles[p.id][1], imports=("x",), native_asset_id=p.id,
                             native_reference_id=p.id, ready=True) for p in pv.assets)
    packet = prepare_request(state, pv.id, cap, auth, bindings, project)
    assert {b.role for b in packet.bindings} == {"camera_motion", "start_continuity", "identity_ref"}
    # 7. the very call the adapter submitted is auditable against the prepared packet (prompt, model, refs bound by digest)
    envelope = host.submitted[0].envelope()
    assert envelope["submitted"] is False and envelope["arguments"]["model"] == "fake-model"
    assert envelope["arguments"]["prompt"] == (cd / "v2v_prompt.txt").read_text(encoding="utf-8")


def test_previs_cut_cannot_be_frozen_before_its_bundle_exists(slice_project):
    from generation_manifest import GmfError
    project = slice_project
    apply_previs_plan.apply(project, write=True)
    add_join_columns(project, relation="time_elision", start="panel")
    code, _ = project_pre_to_pro.project_pre_to_pro(project, force=True)
    assert code == 0
    manifest = lay_out(project, [("GEN-02", [shot("S01-C02", 0, 2)], False, ())])
    with pytest.raises(GmfError, match="previs cut S01-C01"):
        freeze_gmf(project, manifest, batch_check=clean_batch)


def test_unsupported_host_is_planned_as_unsupported_and_never_applied(slice_project):
    project = slice_project
    header = json.loads((project / "04_board/index-header.json").read_text())
    header["aspect"] = "1:1"
    header["previs_host"] = "gflow"
    (project / "04_board/index-header.json").write_text(json.dumps(header))
    plan = stage_bridge._previs_plan(project)
    assert plan["unsupported"] == [CUT] and plan["needs_action"] == []
    assert apply_previs_plan.apply(project, write=True)["changes"] == []


def test_tampered_plate_after_bundle_is_refused_before_any_submit(slice_project):
    project = slice_project
    apply_previs_plan.apply(project, write=True)
    host, fake = FakeAdapter(), Fake()
    assert _run(project, "plate", fake, host)["status"] == "ok" and _run(project, "bundle", fake, host)["status"] == "ok"
    next((project / "04_board/previs" / CUT).glob("plate_*.mp4")).write_bytes(b"swapped right before submit")
    result = _run(project, "v2v", fake, host)
    assert result["status"] == "FAIL" and "bundle_changed" in result["message"] and host.submitted == []


def test_unaccepted_m3_risk_is_reported_but_never_applied(slice_project):
    project = slice_project
    (project / "04_board/previs/intent" / f"{CUT}.json").write_text(json.dumps({
        "format": "previs-intent/1", "cut": CUT, "risk": ["fast_action"], "subjects": [{"id": "a", "motion": "run"}]}))
    plan = stage_bridge._previs_plan(project)
    assert plan["risk_review"] == [CUT] and plan["needs_action"] == []
    assert apply_previs_plan.apply(project, write=True)["changes"] == []
    assert "previs_v2v" not in (project / "04_board/index.csv").read_text()
