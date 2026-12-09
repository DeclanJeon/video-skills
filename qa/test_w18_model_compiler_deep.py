"""Deep regression tests for W18 DES-47 compiler correctness, mode awareness, and provider sync."""
from __future__ import annotations

import datetime
import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
ROOT_SCRIPTS = ROOT / "scripts"

for p in (PRE_SCRIPTS, ROOT_SCRIPTS, ROOT / "qa"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

from test_generation_manifest import clean_batch, project, single_gen  # noqa: E402,F401


def _sample_vpr() -> tuple[str, dict, dict]:
    vpr = (
        "[B1]\nMedium close-up, slow pan left across the workshop.\n\n"
        "[B2]\nWarm nostalgic editorial intent.\n\n"
        "[B3]\nA watchmaker in a leather apron.\n\n"
        "[B4]\nRainy 1980s clockmaker studio, 16:9, 10s.\n\n"
        "[B5]\nShot 1 (0-5s): Action: The watchmaker inspects a brass gear.\n"
        "Shot 2 (5-10s): Action: He sets the gear down cleanly.\n\n"
        "[B6]\nTicking clockwork, soft rain outside. Watchmaker says: \"Time waits for no one.\"\n\n"
        "[B7]\nno slow motion, no flicker, no duplicated props, no background score, no watermark\n\n"
        "[B8]\nMaintain brass watchmaker loupe continuity.\n"
    )
    side = {
        "gen": "GEN-01",
        "duration_s": 10.0,
        "aspect": "16:9",
        "audio_path": "native",
        "generation_mode": "r2v",
        "start_frame": "CHR-01@v1#start",
        "end_frame": "CHR-01@v1#end",
        "shots": [
            {"cut": "S01-C01", "t": [0.0, 5.0]},
            {"cut": "S01-C02", "t": [5.0, 10.0]},
        ],
        "references": [
            {"ref": "CHR-01", "role": "identity_ref", "imports": ["identity", "face"], "excludes": ["background"]},
        ],
    }
    refplan = {
        "gen": "GEN-01",
        "vpr": "VPR-01@v1",
        "model": "kling-3.0",
        "mode": "r2v",
        "slot_budget": {"images": 1, "videos": 0, "audio": 0},
        "elements": [
            {
                "element": "watchmaker",
                "design": "CHR-01@v1#anchor",
                "asset": "CHR-01@v1",
                "role": "identity_ref",
                "delivery": "reference",
                "slot_index": 1,
                "imports": ["identity", "face"],
                "excludes": ["background"],
            },
        ],
    }
    return vpr, side, refplan


def _load_prof(name: str) -> dict:
    return yaml.safe_load((ROOT / "references" / "prompt-profiles" / f"{name}.yaml").read_text(encoding="utf-8"))


def test_w18_01_p0_fixes_inline_shots_sora_positive_and_compat():
    from cp2.prompt_compile import compile_for_model

    vpr, side, refplan = _sample_vpr()

    # 1. Inline B5 action prose must survive for ALL 8 models
    for prof_name in ("google_veo", "bytedance_seedance", "kling", "runway", "openai_sora", "minimax_hailuo", "luma", "alibaba_wan"):
        s = dict(side)
        if prof_name == "runway":
            s["generation_mode"] = "i2v"
            s["shots"] = [{"cut": "S01-C01", "t": [0.0, 5.0]}]
            s["duration_s"] = 5.0
        elif prof_name in ("openai_sora", "minimax_hailuo", "alibaba_wan"):
            s["generation_mode"] = "t2v"
        elif prof_name in ("kling", "luma"):
            s["generation_mode"] = "flf2v"
        res = compile_for_model(vpr, s, model_profile=_load_prof(prof_name), refplan=refplan)
        assert "brass gear" in res["compiled_prompt"], f"{prof_name} lost B5 action text!"

    # 2. Sora preserves 1980s and (0-5s) while stripping container 16:9 / 10s
    sora_side = {**side, "generation_mode": "t2v"}
    sora_res = compile_for_model(vpr, sora_side, model_profile=_load_prof("openai_sora"), refplan=refplan)
    assert "1980s" in sora_res["compiled_prompt"]
    assert "(0-5s)" in sora_res["compiled_prompt"]
    assert sora_res["provider_params"]["seconds"] == 10

    # 3. Veo positive rewrite never leaks "without"
    veo_res = compile_for_model(vpr, side, model_profile=_load_prof("google_veo"), refplan=refplan)
    assert "without" not in veo_res["compiled_prompt"].lower()
    assert "SFX:" in veo_res["compiled_prompt"] or "Ambient:" in veo_res["compiled_prompt"]

    # 4. Compatibility checks enforce verified max_duration_s & quanta without TypeError
    today = datetime.date(2026, 12, 9)
    facts = {
        "model": "kling-3.0",
        "ttl_days": 14,
        "facts": {
            "max_duration_s": {"value": 5, "status": "verified", "source": "doc:https://klingai.com", "verified_at": "2026-12-09"},
            "aspects": {"value": ["16:9"], "status": "verified", "source": "doc:https://klingai.com", "verified_at": "2026-12-09"},
            "duration_quanta": {"value": {"allowed": [5]}, "status": "verified", "source": "doc:https://klingai.com", "verified_at": "2026-12-09"},
        },
    }
    bad = compile_for_model(vpr, {**side, "generation_mode": "flf2v"}, model_profile=_load_prof("kling"), refplan=refplan, model_facts=facts, today=today)
    assert bad["compatibility"]["ok"] is False
    assert any("max_duration_s" in b for b in bad["compatibility"]["blockers"])
    assert all(isinstance(b, str) for b in bad["compatibility"]["blockers"])


def test_w18_02_idiomatic_modes_and_adapter_routing(project: Path):
    from cp2.prompt_compile import compile_for_model
    import model_prompt_adapter

    vpr, side, refplan = _sample_vpr()
    # Runway I2V strips static subject/setting
    rw = compile_for_model(vpr, {**side, "generation_mode": "i2v", "duration_s": 5.0, "shots": [{"cut": "S01-C01", "t": [0.0, 5.0]}]}, model_profile=_load_prof("runway"), refplan=refplan)
    assert "leather apron" not in rw["compiled_prompt"].lower()

    # Seedance binds @image1 inline
    sd = compile_for_model(vpr, side, model_profile=_load_prof("bytedance_seedance"), refplan=refplan)
    assert "@image1" in sd["compiled_prompt"]

    # Hailuo injects directional [Pan left]
    hl = compile_for_model(vpr, {**side, "generation_mode": "t2v"}, model_profile=_load_prof("minimax_hailuo"), refplan=refplan)
    assert "[Pan left]" in hl["compiled_prompt"]

    # Luma keyframes & Wan sampler params
    lm = compile_for_model(vpr, {**side, "generation_mode": "flf2v"}, model_profile=_load_prof("luma"), refplan=refplan)
    assert "frame0" in lm["provider_params"]["keyframes"] and "frame1" in lm["provider_params"]["keyframes"]
    wn = compile_for_model(vpr, {**side, "generation_mode": "t2v"}, model_profile=_load_prof("alibaba_wan"), refplan=refplan)
    assert "cfg_scale" in wn["provider_params"] and "num_inference_steps" in wn["provider_params"]

    single_gen(project)
    cmp_res = model_prompt_adapter.compare_models(project)
    scores = {m["score"] for m in cmp_res["models"]}
    assert len(scores) > 1, "compare_models should differentiate models rather than tying all at 100"
    routed = model_prompt_adapter.route_project_models(project)
    assert routed["routes"] and routed["routes"][0]["recommended_model"]


def test_w18_03_04_adapter_gmf_freeze_and_sync_tools(project: Path, tmp_path: Path):
    import generation_manifest
    import model_prompt_adapter
    import provider_doc_sync

    manifest_path = single_gen(project)
    code, am = model_prompt_adapter.compile_project_for_model(project, "kling-3.0")
    assert code == 0 and am["packets"][0]["payload_sha256"]

    frozen = generation_manifest.freeze_gmf(project, manifest_path, batch_check=clean_batch)
    assert frozen["ok"] is True
    gmf_data = json.loads((project / "generation-manifest-v1.json").read_text(encoding="utf-8"))
    assert gmf_data["gens"][0]["payload_path"]
    assert gmf_data["gens"][0]["payload_sha256"]

    state = generation_manifest.compile_state(project)
    assert state.batch.clips[0].provider_params

    # probe-local & fetch-registry offline mock
    probe = provider_doc_sync.probe_local_models(
        runner=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout='{"models": ["veo-3"]}', stderr="")
    )
    assert probe["tools"]["gflow"]["available"] is True
    fetched = provider_doc_sync.fetch_registry_doc("kling-3.0", fetcher=lambda url: b"<html>kling docs</html>")
    assert fetched["bytes"] == len(b"<html>kling docs</html>") and fetched["sha256"]
