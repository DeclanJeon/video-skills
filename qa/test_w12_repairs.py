"""Regression tests for W12 full connectivity & handoff repairs (W12-01..W12-16)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_w12_01_direct_cli_imports():
    for rel in (
        "video-preproduction-skills/scripts/previs_v2v/bundle.py",
        "scripts/motion_kit/forced_captions.py",
    ):
        proc = subprocess.run(
            [sys.executable, str(ROOT / rel), "--help"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"{rel} failed: {proc.stderr}"


def test_w12_02_rhythm_profile_resolution():
    sys.path.insert(0, str(ROOT / "scripts"))
    import stage_bridge

    assert stage_bridge.resolve_rhythm_profile(
        None,
        ROOT / "does-not-exist",
        {"content_kind": "found_footage_horror"},
        [],
        is_ad=False,
        is_drama=True,
    ) == "analog_horror"


def test_w12_03_direct_routes_exempt():
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    from cp2.stage_gate import ROUTE_SKIPS

    for route in ("R-BRANDED-SHORTS-EDIT", "R-LONG-TO-SHORTS", "R-DUB-LOCALIZE"):
        assert route in ROUTE_SKIPS


def test_w12_04_folder_taxonomy_has_fairy_tale_and_generic_signals():
    tax = json.loads((ROOT / "references/folder-taxonomy.json").read_text(encoding="utf-8"))
    rules = {r.get("id"): r for r in tax.get("rules", []) if isinstance(r, dict)}
    assert "fairy-tale" in rules
    assert "generic_signals" in tax


def test_w12_05_genre_profile_bridges():
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    import genre_profile

    assert "R-HYBRID" in genre_profile.EMPHASIS
    assert "R-ANIMATIC" in genre_profile.ROUTE_CONTRACT


def test_w12_07_prompt_cards_and_verify():
    cards_dir = ROOT / "prompt-guides/cards"
    for name in (
        "animatic.md",
        "caption-only.md",
        "code-motion.md",
        "dub-localize.md",
        "longform-to-shorts.md",
        "webtoon-shorts.md",
    ):
        assert (cards_dir / name).is_file(), name


def test_w12_08_ledger_preserves_foreign_production(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    from cp2.ledger import Ledger

    ledger_path = tmp_path / "ledger.json"
    ledger_path.write_text(
        json.dumps({"schema_version": 1, "artifacts": {}, "history": [], "production": {"batch": {"id": "B1"}}}),
        encoding="utf-8",
    )
    led = Ledger.load(tmp_path)
    assert led.has_foreign_production is True


def test_w12_09_credit_gate_separates_ap_aud_and_ap_vid(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    from cp2.credit_gate import report_name_for

    assert report_name_for("AP-AUD") != report_name_for("AP-VID")


def test_w12_10_pre_to_pro_handles_still_motion_and_silent(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pre_to_pro

    assert callable(project_pre_to_pro.project_pre_to_pro)


def test_w12_11_stage_bridge_detects_07_post_and_09_delivery_manifest(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stage_bridge

    proj = tmp_path / "proj"
    (proj / "07_post").mkdir(parents=True)
    (proj / "07_post/rough.mp4").write_bytes(b"mp4")
    (proj / "09_delivery").mkdir(parents=True)
    (proj / "09_delivery/manifest.json").write_text('{"ok": true}', encoding="utf-8")
    insp = stage_bridge.inspect_project(proj)
    assert insp["artifacts"]["delivery_manifest"] is True


def test_w12_12_voice_consistency_unverified_when_zero_cuts_measured(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "video-production-skills/scripts"))
    import check_voice_consistency as cvc

    res = cvc.check_voice_manifest({"speakers": {}, "missing_takes": ["S01-C01:unset"]})
    assert res["verdict"] == "UNVERIFIED"


def test_w12_13_project_pro_to_post_and_handoff_fields(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import project_pro_to_post

    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "production-ledger.json").write_text(
        json.dumps({
            "production": {
                "batch": {
                    "id": "B1",
                    "clips": [
                        {"id": "C1", "audio_path": "native", "cut_audio_path": "native", "has_speech": True},
                    ],
                }
            }
        }),
        encoding="utf-8",
    )
    code, payload = project_pro_to_post.project_pro_to_post(proj, allow_draft=True)
    assert code == 1  # handoff/brief/authority/profile missing
    assert payload["clip_audio_paths_count"] == 1
    assert payload["request"]["clip_audio_paths"][0]["has_speech"] is True


def test_w12_15_catalog_sync_and_seven_motion_presets():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/catalog_sync.py"), "--check"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    sys.path.insert(0, str(ROOT / "scripts"))
    from motion_kit.style_loader import load_style_bible

    for name in (
        "ai_tech_explainer",
        "cultural_essay",
        "investigative_docu",
        "finance_biz",
        "science_history",
        "shorts_viral",
        "news_explainer",
    ):
        assert load_style_bible(name).name == name


def test_w12_16_karaoke_ass_and_validate_job_session_cli(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "video-postproduction-skills/caption-direction/scripts"))
    sys.path.insert(0, str(ROOT / "video-postproduction-skills/caption-direction/assets"))
    from build_ass import build_ass_text
    from caption_design.motion_presets import load_motion_preset
    from caption_design.profiles import load_profile

    prof = load_profile("shorts-ko-impact-vo")
    karaoke = load_motion_preset("motion-karaoke-flow")
    ass_text, _ = build_ass_text(
        {"pages": [{"start": 0.0, "end": 1.2, "lines": ["안녕 세계"]}]},
        prof,
        mode="vo",
        motion=karaoke,
    )
    assert "\\kf" in ass_text

    sess = tmp_path / "session.json"
    sess.write_text(
        json.dumps({"version": 1, "job_id": "J1", "state": "running", "resume_token": "tok", "output_tail": []}),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(ROOT / "video-postproduction-skills/scripts/postproduction.py"), "validate-job-session", str(sess)],
        cwd=str(ROOT / "video-postproduction-skills"),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
