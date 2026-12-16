"""Regression tests for production draft/480p-first policy and postproduction 1080p upscaling."""
from __future__ import annotations

import datetime
import importlib.util
import json
import sys
from pathlib import Path

import yaml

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

from cp2.prompt_compile import compile_for_model  # noqa: E402
from test_provider_prompt_compiler import _sample_ir  # noqa: E402
import stage_bridge  # noqa: E402


def _load_profile(name: str) -> dict:
    return yaml.safe_load((ROOT / "references/prompt-profiles" / f"{name}.yaml").read_text(encoding="utf-8"))


def test_compile_for_model_enforces_draft_first_then_480p_then_lowest_supported() -> None:
    vpr, side, refplan = _sample_ir()
    today = datetime.date(2026, 12, 16)

    # 1. Draft-capable model (Luma) selects draft mode
    luma_res = compile_for_model(vpr, side, model_profile=_load_profile("luma"), refplan=refplan, today=today)
    assert luma_res["provider_params"]["draft"] is True
    assert luma_res["provider_params"]["quality_tier"] == "draft"
    assert luma_res["provider_params"]["production_resolution_policy"] == "draft_preferred"
    assert luma_res["provider_params"]["post_upscale_target"] == "1080p"

    # 2. 480p-capable models without draft (HappyWan, Alibaba Wan, Seedance, Kling) select 480p
    for pname in ("gentri_happywan", "alibaba_wan", "bytedance_seedance", "kling"):
        res = compile_for_model(vpr, side, model_profile=_load_profile(pname), refplan=refplan, today=today)
        assert res["provider_params"]["resolution"] == "480p", pname
        assert res["provider_params"]["quality_tier"] == "480p", pname
        assert res["provider_params"]["production_resolution_policy"] == "480p_default", pname
        assert res["provider_params"]["post_upscale_target"] == "1080p", pname
        if pname == "kling":
            assert res["provider_params"]["mode"] == "std"

    # 3. Models without draft or 480p (Veo, Sora, Runway) fall back to lowest supported (720p) with reason
    for pname in ("google_veo", "openai_sora", "runway"):
        res = compile_for_model(vpr, side, model_profile=_load_profile(pname), refplan=refplan, today=today)
        assert res["provider_params"]["resolution"] == "720p", pname
        assert res["provider_params"]["production_resolution_policy"] == "fallback_lowest_supported", pname
        assert "480p unsupported" in res["provider_params"]["production_resolution_fallback_reason"]
        assert res["provider_params"]["post_upscale_target"] == "1080p"

    # 4. Verified model_facts draft_mode=True overrides profile and selects draft
    facts_draft = {
        "model": "happywan",
        "ttl_days": 30,
        "facts": {
            "max_duration_s": {"value": 45, "status": "verified", "source": "live", "verified_at": "2026-12-16"},
            "aspects": {"value": ["16:9", "9:16"], "status": "verified", "source": "live", "verified_at": "2026-12-16"},
            "draft_mode": {"value": True, "status": "verified", "source": "live", "verified_at": "2026-12-16"},
            "resolutions": {"value": ["480p", "720p"], "status": "verified", "source": "live", "verified_at": "2026-12-16"},
        },
    }
    res_facts = compile_for_model(
        vpr, side, model_profile=_load_profile("gentri_happywan"), refplan=refplan, model_facts=facts_draft, today=today
    )
    assert res_facts["provider_params"]["draft"] is True
    assert res_facts["provider_params"]["resolution"] == "480p"
    assert res_facts["provider_params"]["production_resolution_policy"] == "draft_preferred"


def test_compile_for_model_clamps_unjustified_1080p_and_honors_explicit_override() -> None:
    vpr, side, refplan = _sample_ir()
    today = datetime.date(2026, 12, 16)
    prof = _load_profile("gentri_happywan")

    clamped = compile_for_model(vpr, {**side, "resolution": "1080p"}, model_profile=prof, refplan=refplan, today=today)
    assert clamped["provider_params"]["resolution"] == "480p"
    assert any("clamped requested '1080p'" in w for w in clamped["compatibility"]["warnings"])

    overridden = compile_for_model(
        vpr,
        {**side, "resolution": "1080p", "resolution_override_reason": "user explicitly requested 1080p native"},
        model_profile=prof,
        refplan=refplan,
        today=today,
    )
    assert overridden["provider_params"]["resolution"] == "1080p"
    assert overridden["provider_params"]["production_resolution_policy"] == "explicit_override"
    assert overridden["provider_params"]["post_upscale_target"] == "none_already_1080p"


def test_remote_upscale_targets_1080p_by_default() -> None:
    upscale_path = ROOT / "video-postproduction-skills/scripts/remote/upscale.py"
    spec = importlib.util.spec_from_file_location("remote_upscale", upscale_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # 16:9 480p / 720p -> 1920x1080
    assert mod.target_1080p_dimensions(854, 480) == (1920, 1080)
    assert mod.target_1080p_dimensions(832, 480) == (1920, 1080)
    assert mod.target_1080p_dimensions(1280, 720) == (1920, 1080)
    # 9:16 480p / 720p -> 1080x1920
    assert mod.target_1080p_dimensions(480, 854) == (1080, 1920)
    assert mod.target_1080p_dimensions(480, 832) == (1080, 1920)
    assert mod.target_1080p_dimensions(720, 1280) == (1080, 1920)
    # 1:1 -> 1080x1080
    assert mod.target_1080p_dimensions(480, 480) == (1080, 1080)
    # Default & legacy integer arg without --raw-scale still target 1080p
    assert mod.resolve_output_dimensions(854, 480) == (1920, 1080)
    assert mod.resolve_output_dimensions(854, 480, "1080p") == (1920, 1080)
    assert mod.resolve_output_dimensions(854, 480, "4") == (1920, 1080)
    assert mod.resolve_output_dimensions(480, 854, "4", raw_scale=True) == (1920, 3416)


def test_stage_bridge_gen_and_p7_encode_draft_480p_and_1080p_upscale() -> None:
    gen_spec = stage_bridge._stage_spec("GEN", "PROJ", False)
    p7_spec = stage_bridge._stage_spec("P7", "PROJ", False)

    assert any("draft mode" in g and "480p" in g for g in gen_spec["exit_gates"])
    assert any("720p/1080p" in f for f in gen_spec["forbidden_shortcuts"])
    assert any("1080p" in g and "burn-in" in g for g in p7_spec["exit_gates"])
    assert any("non-1080p" in f for f in p7_spec["forbidden_shortcuts"])


def test_project_pro_to_post_flags_upscale_required_for_480p_takes(tmp_path: Path) -> None:
    import project_pro_to_post as p2p

    ledger = {
        "production": {
            "batch": {"id": "B1", "revision": 1, "scope_revision": "s1", "clips": [{"id": "GEN-01", "audio_path": "separate"}]},
            "selections": [
                {"take": {"clip_id": "GEN-01", "width": 854, "height": 480}},
            ],
        }
    }
    (tmp_path / "production-ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    _, res = p2p.project_pro_to_post(tmp_path, allow_draft=True)
    assert res["upscale_required"] is True
    assert res["upscale_target"] == "1080p"
    assert res["low_res_clips"] == ["GEN-01"]
