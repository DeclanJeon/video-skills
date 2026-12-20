"""Tests for Fish Audio voice cloning, Typecast narration, native fallback, and stage gates."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "scripts", ROOT / "qa"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

from backends import by_name  # noqa: E402
from backends.tts import prepare_fish_audio_call, resolve_voice_backend, validate_tts_job  # noqa: E402
import project_pro_to_post as p2p  # noqa: E402
import stage_bridge  # noqa: E402


def test_fish_audio_registered_as_canonical_cloud_clone_backend() -> None:
    fish = by_name("fish-audio")
    assert fish.kind == "tts"
    assert fish.tier == "cloud-api"
    assert fish.provides == "tts_clone"
    assert fish.canonical is True
    assert fish.status == "active"


def test_resolve_voice_backend_policy_matrix() -> None:
    # 1. Reference voice cloning -> Fish Audio Priority 1, must complete in preproduction before QA4
    clone = resolve_voice_backend("dialogue", needs_cloning=True, has_reference_voice=True)
    assert clone["backend"] == "fish-audio"
    assert clone["stage"] == "preproduction"
    assert clone["must_complete_before"] == "QA4"
    assert clone["bind_to_video_model"] is True
    assert clone["fallback"] == "video_model_native"

    # 2. Narration (non-acting) -> Typecast default, designed in preproduction, executed in production Wave 2, mixed in postproduction
    nar = resolve_voice_backend("narration")
    assert nar["backend"] == "typecast"
    assert nar["design_stage"] == "preproduction"
    assert nar["execution_stage"] == "production"
    assert nar["mix_stage"] == "postproduction"
    assert nar["bind_to_video_model"] is False
    assert nar["fallback"] == "video_model_native"

    # 3. Narration preserving an existing character's original voice -> Fish Audio clone
    nar_chr = resolve_voice_backend("NAR", has_original_character_voice=True)
    assert nar_chr["backend"] == "fish-audio"
    assert nar_chr["mode"] == "voice_clone"
    assert nar_chr["design_stage"] == "preproduction"
    assert nar_chr["execution_stage"] == "production"
    assert nar_chr["mix_stage"] == "postproduction"
    assert nar_chr["fallback"] == "video_model_native"

    # 4. No reference voice provided -> video model native sound
    no_ref = resolve_voice_backend("dialogue", needs_cloning=False, has_reference_voice=False)
    assert no_ref["backend"] == "video_model_native"
    assert no_ref["fallback"] == "video_model_native"


def test_prepare_fish_audio_call_requires_consent_and_reference_sha(tmp_path: Path) -> None:
    bad_job = {
        "format": "tts-job/1",
        "job_id": "TTS-FISH-01",
        "backend": "fish-audio",
        "voice": {"speaker_id": "CHR-01", "consent": "explicit"},
        "units": [{"unit_id": "u1", "text": "대사 테스트"}],
        "approval": {"statement": "AP-AUD 승인"},
    }
    errs = validate_tts_job(bad_job)
    assert any("reference_sha256" in e for e in errs)

    good_job = {
        **bad_job,
        "voice": {"speaker_id": "CHR-01", "consent": "explicit", "reference_sha256": "a" * 64},
    }
    pkt = prepare_fish_audio_call(tmp_path, good_job)
    assert pkt["backend"] == "fish-audio"
    assert (tmp_path / "tts" / "TTS-FISH-01.call.json").is_file()


def test_stage_bridge_exposes_voice_policy_and_gates() -> None:
    audit = stage_bridge._audit_audio_path(Path("."), None, [])
    vp = audit["voice_policy"]
    assert vp["voice_clone_priority_1"] == "fish-audio"
    assert vp["voice_clone_stage"] == "preproduction"
    assert vp["narration_default_tts"] == "typecast"
    assert vp["narration_character_clone_tts"] == "fish-audio"
    assert vp["narration_design_stage"] == "preproduction"
    assert vp["narration_execution_stage"] == "production"
    assert vp["bgm_ost_stage"] == "production"
    assert vp["no_reference_voice_default"] == "video_model_native"
    assert vp["voice_fallback"] == "video_model_native"

    p5b = stage_bridge._stage_spec("P5B_VOICE", "PROJ", False)
    p7 = stage_bridge._stage_spec("P7", "PROJ", False)
    assert any("Fish Audio" in g and "QA4" in g for g in p5b["exit_gates"])
    assert any("narration_plan" in g and "Typecast" in g for g in p7["exit_gates"])


def test_project_pro_to_post_forwards_narration_plan(tmp_path: Path) -> None:
    (tmp_path / "production-ledger.json").write_text(
        json.dumps({"production": {"batch": {"id": "B1", "revision": 1, "scope_revision": "s1", "clips": []}}}),
        encoding="utf-8",
    )
    nar_plan = {
        "design_stage": "preproduction",
        "execution_stage": "production",
        "mix_stage": "postproduction",
        "default_tts_backend": "typecast",
        "voice_clone_backend": "fish-audio",
        "fallback": "video_model_native",
        "segments": [{"cut": "S01-C01", "t_start": 0.0, "t_end": 4.0}],
    }
    (tmp_path / "production-source-map-v1.json").write_text(
        json.dumps({"narration_plan": nar_plan}),
        encoding="utf-8",
    )
    _, res = p2p.project_pro_to_post(tmp_path, allow_draft=True)
    assert res["narration_plan"] == nar_plan
