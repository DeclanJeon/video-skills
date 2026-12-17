"""Regression tests for W16 pipeline crash & E2E bridge fixes."""
from __future__ import annotations

import json
import sys
import wave
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
ROOT_SCRIPTS = ROOT / "scripts"
POST_ROOT = ROOT / "video-postproduction-skills"

for p in (PRE_SCRIPTS, ROOT_SCRIPTS, POST_ROOT, ROOT / "qa"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

from test_generation_manifest import project as gm_project  # noqa: E402,F401


def test_w16_01_credit_gate_ap_aud_and_model_facts_t_start_end(tmp_path: Path):
    from cp2 import credit_gate
    import model_facts as root_model_facts

    (tmp_path / "04_board").mkdir()
    (tmp_path / "04_board" / "index.csv").write_text(
        "cut,t_start,t_end,voice_ref\nS01-C01,0.0,4.5,CHR-01\nS01-C02,4.5,10.0,CHR-02\n",
        encoding="utf-8",
    )
    (tmp_path / "04_board" / "index-header.json").write_text(json.dumps({"model": "kling"}), encoding="utf-8")
    (tmp_path / "06_prompt").mkdir()

    rep = credit_gate.build_report(tmp_path, gate="AP-AUD")
    assert rep["targets"]["gen_count"] == 0
    assert rep["targets"]["cut_count"] == 2
    assert rep["targets"]["billed_clip_count"] == 2

    durations = root_model_facts._board_durations(tmp_path)
    assert durations == [4.5, 5.5]


def test_w16_02_project_pre_to_pro_keeps_previs_v2v_as_coverage_cut(gm_project: Path, monkeypatch):
    import csv
    import project_pre_to_pro

    monkeypatch.setattr(project_pre_to_pro, "lint_project", lambda *a, **kw: [])
    idx_path = gm_project / "04_board" / "index.csv"
    with idx_path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0].keys())
    if "render_mode" not in fields:
        fields.append("render_mode")
    rows[0]["render_mode"] = "previs_v2v"
    for r in rows[1:]:
        r["render_mode"] = "i2v"
    with idx_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    code, payload = project_pre_to_pro.project_pre_to_pro(gm_project, force=True)
    assert code == 0, payload
    smap = json.loads((gm_project / "production-source-map-v1.json").read_text(encoding="utf-8"))
    assert rows[0]["cut"] in [c["cut"] for c in smap["cuts"]]            # DES-60: previs is an ordinary cut for coverage
    assert rows[0]["cut"] not in [c["cut"] for c in smap["non_packet_cuts"]]
    prod = json.loads((gm_project / "production-input-v1.json").read_text(encoding="utf-8"))
    assert rows[0]["cut"] in [s["id"] for s in prod["shots"]]


def _previs_rows(gm_project: Path):
    import csv
    idx_path = gm_project / "04_board" / "index.csv"
    with idx_path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0].keys())
    if "render_mode" not in fields:
        fields.append("render_mode")
    rows[0]["render_mode"] = "previs_v2v"
    for r in rows[1:]:
        r["render_mode"] = "i2v"
    with idx_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return rows[0]["cut"]


def _previs_record(gm_project, monkeypatch, *, write_manifest, tamper=False):
    import hashlib
    import project_pre_to_pro
    monkeypatch.setattr(project_pre_to_pro, "lint_project", lambda *a, **kw: [])
    cut = _previs_rows(gm_project)
    if write_manifest:
        cd = gm_project / "04_board" / "previs" / cut
        cd.mkdir(parents=True, exist_ok=True)
        clip = cd / f"v2v_{cut}.final.mp4"
        clip.write_bytes(b"clip")
        sha = hashlib.sha256(b"clip").hexdigest()
        if tamper:
            clip.write_bytes(b"swapped")
        (cd / "previs-v2v-manifest.json").write_text(json.dumps({
            "v2v": {"output": {"path": clip.name, "sha256": sha}, "post_camera_fix": {"scale": 1.19}},
            "camera_qa": {"verdict": "PASS"}, "plate": {"engine": "THREEJS", "engine_fallback_from": "BONEDRY"},
            "audio_stripped": True, "fallback_from": None, "limits": ["scope: 5s single shot"]}), encoding="utf-8")
    code, payload = project_pre_to_pro.project_pre_to_pro(gm_project, force=True)
    assert code == 0, payload
    smap = json.loads((gm_project / "production-source-map-v1.json").read_text(encoding="utf-8"))
    return cut, next(c for c in smap["cuts"] if c["cut"] == cut)["previs_clip"]


def test_previs_clip_is_handed_to_production_by_manifest(gm_project: Path, monkeypatch):
    cut, rec = _previs_record(gm_project, monkeypatch, write_manifest=True)
    assert rec["status"] == "ready" and rec["clip_matches_manifest"] is True
    assert rec["clip"] == f"04_board/previs/{cut}/v2v_{cut}.final.mp4" and rec["camera_qa_verdict"] == "PASS"
    assert rec["plate_engine"] == "THREEJS" and rec["plate_engine_fallback_from"] == "BONEDRY"
    assert rec["post_camera_fix"] == {"scale": 1.19} and rec["audio_stripped"] is True


def test_previs_clip_pending_without_manifest_and_blocked_when_clip_changed(gm_project: Path, monkeypatch):
    _, rec = _previs_record(gm_project, monkeypatch, write_manifest=False)
    assert rec == {"status": "pending_previs_handoff", "manifest": None}


def test_previs_clip_blocked_when_clip_no_longer_matches_manifest(gm_project: Path, monkeypatch):
    _, rec = _previs_record(gm_project, monkeypatch, write_manifest=True, tamper=True)
    assert rec["status"] == "blocked" and rec["clip_matches_manifest"] is False


def test_w16_03_project_pro_to_post_stem_role_and_scaffold(tmp_path: Path):
    import project_pro_to_post
    from postproduction.audio_models import StemAsset

    wav_path = tmp_path / "07_takes" / "dx_01.wav"
    wav_path.parent.mkdir(parents=True)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(48000)
        wf.writeframes(b"\x00\x00" * 4800)

    (tmp_path / "production-ledger.json").write_text(
        json.dumps({
            "production": {
                "batch": {"id": "demo-proj", "scope_revision": "1", "clips": [{"id": "GEN-01", "audio_path": "separate"}]},
                "selections": [
                    {
                        "take": {
                            "clip_id": "GEN-01",
                            "external_audio_stems": [{"id": "STEM-DX-01", "role": "dialogue", "path": "07_takes/dx_01.wav"}],
                        }
                    }
                ],
            }
        }),
        encoding="utf-8",
    )
    (tmp_path / "handoff.json").write_text(json.dumps({"batch_id": "demo-proj"}), encoding="utf-8")

    created = project_pro_to_post.scaffold_post_inputs(tmp_path)
    # DES-63 r6: scaffold never creates edit-authority (self-approval is fake evidence)
    assert set(created.keys()) == {"edit_brief", "delivery_profile"}
    assert not (tmp_path / "09_delivery/edit-authority.json").exists()

    brief_path = Path(created["edit_brief"])
    brief = json.loads(brief_path.read_text(encoding="utf-8"))
    brief["required_stems"] = ["STEM-DX-01"]
    brief_path.write_text(json.dumps(brief), encoding="utf-8")

    code, payload = project_pro_to_post.project_pro_to_post(tmp_path, allow_draft=True)
    assert code == 1  # real edit-authority still missing; scaffold draft is not approval
    assert "edit-authority.json" in payload["missing"]
    assert any("draft_unapproved" in w for w in payload["warnings"])
    stems = payload["request"]["stems"]
    assert len(stems) == 1
    validated = StemAsset.model_validate(stems[0])
    assert validated.role == "DX"
    assert validated.sample_rate == 48000
    assert validated.channels == 1
    assert validated.sample_count == 4800


def test_w16_05_dub_localize_blocks_unapproved_and_stage_bridge_no_phantom(tmp_path: Path):
    import dub_localize
    import stage_bridge

    align_path = tmp_path / "align.json"
    align_path.write_text(
        json.dumps({
            "placements": [
                {"status": "measured", "wav": "u1.wav", "placement": {"start_s": 0.0, "approved": False}}
            ]
        }),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="approved"):
        dub_localize.mix_voiceover(tmp_path / "orig.mp4", tmp_path, align_path, tmp_path / "out.mp4", require_approved=True)

    (tmp_path / "00_brief").mkdir(exist_ok=True)
    (tmp_path / "00_brief" / "GPR.json").write_text(json.dumps({"route": "R-DUB-LOCALIZE"}), encoding="utf-8")
    spec = stage_bridge.build_bridge_payload(project=tmp_path, stage="GEN", goal="final", genre="drama")
    assert any("--wav-dir" in cmd and "align " in cmd for cmd in spec["mandatory_commands"])
    assert "QAR-5" not in (ROOT_SCRIPTS / "stage_bridge.py").read_text(encoding="utf-8")
