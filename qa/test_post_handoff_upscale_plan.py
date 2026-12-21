"""DES-63 round 6: post handoff upscale_plan pin, scaffold authority boundary,
canvas targets, method disclosure, exception table, remote upscale safeguards."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for path in (
    ROOT / "scripts",
    ROOT / "video-preproduction-skills" / "scripts",
    ROOT / "video-production-skills",
    ROOT / "video-postproduction-skills",
    ROOT / "qa",
):
    sp = str(path)
    if sp not in sys.path:
        sys.path.insert(0, sp)

import project_pro_to_post as p2p  # noqa: E402


def _ledger(tmp_path: Path, selections, clips=None) -> None:
    ledger = {"production": {
        "batch": {"id": "B1", "revision": 1, "scope_revision": "s1",
                  "clips": clips or [{"id": "GEN-01", "audio_path": "separate"}]},
        "selections": selections,
    }}
    (tmp_path / "production-ledger.json").write_text(json.dumps(ledger), encoding="utf-8")


def test_upscale_plan_pinned_in_intake_request_with_unknown_warning(tmp_path):
    _ledger(tmp_path, [
        {"take": {"clip_id": "GEN-01", "width": 854, "height": 480}},
        {"take": {"clip_id": "GEN-02"}},
    ], clips=[{"id": "GEN-01", "resolution_exception": "face_closeup"}, {"id": "GEN-02"}])
    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief/direction-brief.json").write_text(json.dumps(
        {"axes": {"format_style": {"value": "16:9 24fps", "source": "explicit", "structured": {}}}}),
        encoding="utf-8")
    _, res = p2p.project_pro_to_post(tmp_path, allow_draft=True, scaffold_missing=True)
    plan = res["upscale_plan"]
    assert plan["required"] is True
    assert plan["clips"] == [{
        "clip_id": "GEN-01", "src_w": 854, "src_h": 480,
        "target_w": 1920, "target_h": 1080, "method": "lanczos",
        "resolution_exception": "face_closeup", "quality_review_required": True,
    }]
    assert plan["unknown_resolution_clips"] == ["GEN-02"]
    assert any("GEN-02" in w and "unknown" in w for w in res["warnings"])
    # pinned in the actual intake file, not console-only
    on_disk = json.loads((tmp_path / "post-intake-request-v1.json").read_text(encoding="utf-8"))
    assert on_disk["upscale_plan"] == plan
    from postproduction.intake_models import UpscalePlan
    assert UpscalePlan.model_validate_json(json.dumps(plan)).clips[0].method == "lanczos"


def test_canvas_targets_letterbox_cinemascope_and_vertical():
    assert p2p.canvas_for_aspect("16:9") == (1920, 1080)
    assert p2p.canvas_for_aspect("9:16") == (1080, 1920)
    assert p2p.canvas_for_aspect("1:1") == (1080, 1080)
    assert p2p.canvas_for_aspect("4:5") == (1080, 1350)
    assert p2p.canvas_for_aspect("2.39:1") == (1920, 1080)  # letterbox canvas, not 2584x1080
    assert p2p.fit_inside_canvas(854, 357, 1920, 1080) == (1920, 802)
    plan, low = p2p.build_upscale_plan(
        [{"take": {"clip_id": "C1", "width": 854, "height": 357}}], canvas=(1920, 1080))
    assert low == ["C1"] and plan["clips"][0]["target_w"] == 1920
    # already canvas-width cinemascope needs no upscale despite short edge < 1080
    plan2, low2 = p2p.build_upscale_plan(
        [{"take": {"clip_id": "C2", "width": 1920, "height": 802}}], canvas=(1920, 1080))
    assert plan2["required"] is False and low2 == []


def test_scaffold_drafts_only_no_authority_unknown_profile(tmp_path):
    _ledger(tmp_path, [{"take": {"clip_id": "GEN-01", "width": 854, "height": 480}}])
    created = p2p.scaffold_post_inputs(tmp_path)
    assert set(created) == {"edit_brief", "delivery_profile"}
    assert not (tmp_path / "09_delivery/edit-authority.json").exists()
    brief = json.loads(Path(created["edit_brief"]).read_text(encoding="utf-8"))
    profile = json.loads(Path(created["delivery_profile"]).read_text(encoding="utf-8"))
    assert brief["status"] == profile["status"] == "draft_unapproved"
    # no direction-brief/source-map: unknown, never invented 1920x1080/24fps
    assert profile["width"] is None and profile["height"] is None and profile["fps"] is None
    code, res = p2p.project_pro_to_post(tmp_path, allow_draft=True)
    assert code == 1 and "edit-authority.json" in res["missing"]
    assert any("canvas unknown" in w for w in res["warnings"])
    assert res["upscale_plan"]["clips"][0]["target_w"] is None


def test_scaffold_profile_derived_from_direction_brief(tmp_path):
    _ledger(tmp_path, [])
    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief/direction-brief.json").write_text(json.dumps(
        {"axes": {"format_style": {"value": "세로 9:16, 30fps", "source": "explicit", "structured": {}}}}),
        encoding="utf-8")
    created = p2p.scaffold_post_inputs(tmp_path)
    profile = json.loads(Path(created["delivery_profile"]).read_text(encoding="utf-8"))
    assert (profile["width"], profile["height"], profile["fps"]) == (1080, 1920, {"num": 30, "den": 1})


def test_draft_authority_rejected_in_projection(tmp_path):
    _ledger(tmp_path, [{"take": {"clip_id": "GEN-01", "width": 854, "height": 480}}])
    p2p.scaffold_post_inputs(tmp_path)
    (tmp_path / "handoff.json").write_text(json.dumps({"batch_id": "B1"}), encoding="utf-8")
    auth = {"id": "auth-B1", "project_id": "B1", "receiver": "postproduction-supervisor",
            "handoff_digest": "0" * 64, "scope_revision": "1",
            "brief_digest": "a" * 64, "profile_digest": "b" * 64,
            "allowed_changes": [], "assets": [], "audio_grants": [],
            "evidence": {"id": "e", "version": "1", "path": "x.json", "sha256": "c" * 64},
            "status": "draft_unapproved"}
    (tmp_path / "09_delivery/edit-authority.json").write_text(json.dumps(auth), encoding="utf-8")
    code, res = p2p.project_pro_to_post(tmp_path, allow_draft=True)
    assert code == 1 and "edit-authority.json" in res["missing"]
    assert res["request"]["authority"] is None
    assert any("rejected" in w for w in res["warnings"])


def test_finish_evidence_separates_size_pass_and_quality_review():
    from postproduction.finish_evidence import _op_verdict
    from postproduction.finish_ops import OpResult, UPSCALE_METHOD_DISCLOSURE, fit_inside_canvas
    from postproduction.quality_models import QualityVerdict

    assert "plain resize" in UPSCALE_METHOD_DISCLOSURE["lanczos"]
    assert "not guaranteed" in UPSCALE_METHOD_DISCLOSURE["ai_remote"]
    assert fit_inside_canvas(854, 357, 1920, 1080) == (1920, 802)

    def ev(**m):
        base = {"size_pass": 1.0, "quality_review_required": 0.0, "quality_reviewed": 0.0}
        return OpResult(op="upscale", input_sha256="a" * 64, output_sha256="b" * 64,
                        command=(), measurements={**base, **m})

    assert _op_verdict(ev()) == QualityVerdict.PASS
    assert _op_verdict(ev(size_pass=0.0)) == QualityVerdict.FAIL
    # face/text cut: size PASS alone is UNVERIFIED until human review recorded
    assert _op_verdict(ev(quality_review_required=1.0)) == QualityVerdict.UNVERIFIED
    assert _op_verdict(ev(quality_review_required=1.0, quality_reviewed=1.0)) == QualityVerdict.PASS


def test_remote_upscale_raw_scale_approval_and_sync_assessment(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "remote_upscale_r6", ROOT / "video-postproduction-skills/scripts/remote/upscale.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    try:
        mod.parse_cli(["in.mp4", "out.mp4", "m", "4", "--raw-scale"])
        raise AssertionError("raw-scale without approval must be refused")
    except ValueError as exc:
        assert "approval" in str(exc)
    cli = mod.parse_cli(["in.mp4", "out.mp4", "m", "4", "--raw-scale",
                         "--raw-scale-approval", "Declan approved 2026-12-17"])
    assert cli["raw_scale"] and "Declan" in cli["raw_scale_approval"]
    src = {"width": 854, "height": 480, "fps": 24.0, "duration_s": 5.0, "audio_duration_s": 5.0}
    good = {"width": 1920, "height": 1080, "fps": 24.0, "duration_s": 5.04, "audio_duration_s": 5.0}
    assert mod.assess_sync(src, good)["sync_ok"] is True
    drift = {**good, "duration_s": 5.6, "audio_duration_s": 5.0}
    assert mod.assess_sync(src, drift)["sync_ok"] is False
    unknown = {"width": None, "height": None, "fps": None, "duration_s": None, "audio_duration_s": None}
    assert mod.assess_sync(src, unknown)["sync_ok"] is False
    marker = mod.mark_invalid(str(tmp_path / "out.mp4"), "sync failed")
    assert json.loads(Path(marker).read_text(encoding="utf-8"))["valid"] is False


def test_resolution_exception_table_and_warnings(monkeypatch):
    from production.resolution_policy import (
        enforce_production_resolution, select_production_generation_spec, valid_resolution_exception)
    from production.models import Capability, Clip

    assert valid_resolution_exception("face_closeup") == "face_closeup"
    assert valid_resolution_exception("bogus") is None
    spec = select_production_generation_spec(
        supports_draft=True, override_resolution="1080p", override_reason="hero cut")
    assert spec["warnings"] and spec["resolution_exception"] == "none"
    spec2 = select_production_generation_spec(
        supports_draft=True, override_resolution="1080p", override_reason="hero cut",
        resolution_exception="hero")
    assert spec2["warnings"] == [] and spec2["resolution_exception"] == "hero"

    cap = Capability.model_construct(mode="std", width=1920, height=1080)
    clip = Clip.model_construct(id="GEN-01", provider_params={})
    legacy = enforce_production_resolution(cap, clip)
    assert legacy["policy"] == "legacy_unpinned" and legacy["warnings"]
    monkeypatch.setenv("CP2_PRODUCTION_RESOLUTION_LOCK", "off")
    off = enforce_production_resolution(cap, clip)
    assert off["policy"] == "disabled" and off["env_lock_off"] is True and off["warnings"]


def test_credit_report_resolution_comparison(tmp_path):
    from cp2 import credit_gate

    items = [
        {"stage": "draft", "model": "m", "unit": "credits", "unit_price": 10, "qty": 8,
         "known": True, "native_unit_price": 40, "resolution_exception": "none"},
        {"stage": "final", "model": "m", "unit": "credits", "unit_price": 40, "qty": 2,
         "known": True, "native_unit_price": 40, "resolution_exception": "face_closeup"},
    ]
    comp = credit_gate.resolution_comparison(items)
    assert comp["planned_draft_total"] == 160 and comp["native_alternative_total"] == 400
    assert comp["draft_saving"] == 240 and comp["exception_qty"] == 2
    assert credit_gate.resolution_comparison([{"qty": 1, "unit_price": 5}]) is None
    rep = credit_gate.build_report(tmp_path, line_items=items)
    assert rep["resolution_comparison"]["draft_saving"] == 240
    assert any("native alternative" in line for line in rep["summary_lines"])
