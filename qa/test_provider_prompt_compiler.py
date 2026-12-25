"""Regression tests for DES-47 Provider Doc Sync & Model-Aware Prompt Compiler (W15)."""
from __future__ import annotations

import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "qa"))
from test_generation_manifest import clean_batch, project, single_gen  # noqa: E402,F401


def _sample_ir() -> tuple[str, dict, dict]:
    vpr = (
        "[B1]\nMedium close-up, slow pan left across the workshop.\n\n"
        "[B2]\nWarm nostalgic editorial intent.\n\n"
        "[B3]\nA watchmaker in a leather apron.\n\n"
        "[B4]\nRainy 1980s clockmaker studio, 16:9, 10s.\n\n"
        "[B5]\nShot 1 (0-5s): Action: The watchmaker inspects a brass gear.\n"
        "Shot 2 (5-10s): Action: He sets the gear down cleanly.\n\n"
        "[B6]\nTicking clockwork, soft rain outside.\n\n"
        "[B7]\nno slow motion, no flicker, no duplicated props, no background score\n\n"
        "[B8]\nMaintain brass watchmaker loupe continuity.\n"
    )
    side = {
        "gen": "GEN-01",
        "duration_s": 10.0,
        "aspect": "16:9",
        "audio_path": "separate",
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


def test_w15_02_03_registry_and_all_8_profiles_valid():
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    from cp2.prompt_dialects import PROVIDER_DIALECTS

    reg = yaml.safe_load((ROOT / "references/provider-doc-registry.yaml").read_text(encoding="utf-8"))
    schema = yaml.safe_load((ROOT / "references/prompt-profiles/_schema.yaml").read_text(encoding="utf-8"))
    assert len(reg["providers"]) >= 8
    assert {"fal_ai", "replicate", "artificial_analysis", "local_mcp"} <= set(reg["aggregators"])

    for prov in reg["providers"]:
        assert prov["dialect"] in PROVIDER_DIALECTS
        prof = yaml.safe_load((ROOT / prov["prompt_profile"]).read_text(encoding="utf-8"))
        for rk in schema["required_keys"]:
            assert rk in prof, f"{prov['id']} missing {rk}"
        assert prof["negative_prompt_mode"] in schema["allowed_negative_modes"]
        for bk in prof["block_order"]:
            assert bk in schema["allowed_block_keys"]


def test_registry_model_ids_are_canonical_models_not_host_pins():
    from collections import Counter

    reg = yaml.safe_load((ROOT / "references/provider-doc-registry.yaml").read_text(encoding="utf-8"))
    models = [model for prov in reg["providers"] for model in prov.get("models", [])]
    assert all("@" not in model for model in models), "host/version pins belong in model facts or execution recipes"
    duplicates = [model for model, count in Counter(models).items() if count > 1]
    assert not duplicates, f"duplicate canonical model ids across registry providers: {duplicates}"


def test_w15_04_all_9_dialects_render_slots():
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    from cp2.prompt_dialects import PROVIDER_DIALECTS, render_slot_mappings

    _, side, refplan = _sample_ir()
    for d in PROVIDER_DIALECTS:
        lines = render_slot_mappings(side, refplan, dialect=d)
        assert len(lines) == 1, d
        assert "watchmaker" in lines[0]


def test_w15_05_compile_for_model_semantics():
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    from cp2.prompt_compile import compile_for_model

    vpr, side, refplan = _sample_ir()

    veo = yaml.safe_load((ROOT / "references/prompt-profiles/google_veo.yaml").read_text(encoding="utf-8"))
    res_veo = compile_for_model(vpr, side, model_profile=veo, refplan=refplan, today=datetime.date(2026, 12, 9))
    assert res_veo["compiled_prompt"].startswith("Medium close-up")
    assert "no slow motion" not in res_veo["compiled_prompt"]
    assert res_veo["negative_rewrite_notes"]

    seed = yaml.safe_load((ROOT / "references/prompt-profiles/bytedance_seedance.yaml").read_text(encoding="utf-8"))
    res_seed = compile_for_model(vpr, side, model_profile=seed, refplan=refplan, today=datetime.date(2026, 12, 9))
    assert "@image1" in res_seed["compiled_prompt"]
    assert "no slow motion" in res_seed["compiled_prompt"]

    kling = yaml.safe_load((ROOT / "references/prompt-profiles/kling.yaml").read_text(encoding="utf-8"))
    res_kling = compile_for_model(vpr, side, model_profile=kling, refplan=refplan, today=datetime.date(2026, 12, 9))
    assert "<<<image_1>>>" in res_kling["compiled_prompt"]
    assert "no slow motion" not in res_kling["compiled_prompt"]
    assert "no slow motion" in res_kling["negative_prompt"]

    sora = yaml.safe_load((ROOT / "references/prompt-profiles/openai_sora.yaml").read_text(encoding="utf-8"))
    res_sora = compile_for_model(vpr, side, model_profile=sora, refplan=refplan, today=datetime.date(2026, 12, 9))
    assert "16:9" not in res_sora["compiled_prompt"]
    assert res_sora["provider_params"].get("detected_aspect_or_res") == "16:9"

    hailuo = yaml.safe_load((ROOT / "references/prompt-profiles/minimax_hailuo.yaml").read_text(encoding="utf-8"))
    res_hailuo = compile_for_model(vpr, side, model_profile=hailuo, refplan=refplan, today=datetime.date(2026, 12, 9))
    assert "[Pan left]" in res_hailuo["compiled_prompt"]

    for pname in ("runway", "luma", "alibaba_wan"):
        prof = yaml.safe_load((ROOT / f"references/prompt-profiles/{pname}.yaml").read_text(encoding="utf-8"))
        res = compile_for_model(vpr, side, model_profile=prof, refplan=refplan, today=datetime.date(2026, 12, 9))
        assert res["compiled_prompt"].strip()


def _kling_fresh_check_date() -> str:
    """A deterministic wall-clock inside the profile's TTL, derived from its own verified_at.

    The lifecycle test exercises facts-sync mechanics, not the real-world freshness alarm, so it pins
    the clock two days after the profile's verification — fresh today, after any future refresh.
    """
    profile = yaml.safe_load((ROOT / "references/prompt-profiles/kling.yaml").read_text(encoding="utf-8"))
    verified_at = datetime.date.fromisoformat(str(profile["verified_at"]))
    return (verified_at + datetime.timedelta(days=2)).isoformat()


def test_w15_06_provider_doc_sync_cli_lifecycle(tmp_path: Path):
    cli = str(ROOT / "scripts/provider_doc_sync.py")
    pinned = _kling_fresh_check_date()
    p_init = subprocess.run([sys.executable, cli, "init-facts", "--model", "kling-3.0", "--project", str(tmp_path), "--json"], capture_output=True, text=True)
    assert p_init.returncode == 0, p_init.stderr

    p_strict_fail = subprocess.run([sys.executable, cli, "check", "--model", "kling-3.0", "--project", str(tmp_path), "--strict", "--today", pinned, "--json"], capture_output=True, text=True)
    assert p_strict_fail.returncode == 3
    assert json.loads(p_strict_fail.stdout)["fetch_required"] is True

    facts_in = tmp_path / "synced.json"
    facts_in.write_text(json.dumps({
        "max_duration_s": 10,
        "aspects": ["16:9", "9:16"],
        "duration_quanta": {"unit_s": 5, "allowed": [5, 10], "rounding": "ceil"},
    }), encoding="utf-8")
    p_rec = subprocess.run([
        sys.executable, cli, "record-sync", "--model", "kling-3.0", "--project", str(tmp_path),
        "--facts-json", str(facts_in), "--source-url", "https://docs.klingai.com/", "--verified-at", pinned, "--json",
    ], capture_output=True, text=True)
    assert p_rec.returncode == 0, p_rec.stderr

    p_strict_ok = subprocess.run([sys.executable, cli, "check", "--model", "kling-3.0", "--project", str(tmp_path), "--strict", "--today", pinned, "--json"], capture_output=True, text=True)
    assert p_strict_ok.returncode == 0, p_strict_ok.stdout
    assert json.loads(p_strict_ok.stdout)["fetch_required"] is False


def test_w15_06b_expired_profile_still_requires_fetch_with_fresh_facts(tmp_path: Path):
    """The freshness alarm is deterministic coverage: fresh facts never substitute for an expired profile."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import provider_doc_sync as pds

    cli = str(ROOT / "scripts/provider_doc_sync.py")
    pinned = _kling_fresh_check_date()
    subprocess.run([sys.executable, cli, "init-facts", "--model", "kling-3.0", "--project", str(tmp_path)], capture_output=True, text=True, check=True)
    facts_in = tmp_path / "synced.json"
    facts_in.write_text(json.dumps({
        "max_duration_s": 10,
        "aspects": ["16:9", "9:16"],
        "duration_quanta": {"unit_s": 5, "allowed": [5, 10], "rounding": "ceil"},
    }), encoding="utf-8")
    subprocess.run([
        sys.executable, cli, "record-sync", "--model", "kling-3.0", "--project", str(tmp_path),
        "--facts-json", str(facts_in), "--source-url", "https://docs.klingai.com/", "--verified-at", pinned,
    ], capture_output=True, text=True, check=True)

    profile = yaml.safe_load((ROOT / "references/prompt-profiles/kling.yaml").read_text(encoding="utf-8"))
    verified_at = datetime.date.fromisoformat(str(profile["verified_at"]))
    ttl = int(profile.get("ttl_days") or 14)
    # Profile age ttl+1 (expired) while facts — recorded two days after verification — are ttl-1 (fresh).
    beyond_ttl = verified_at + datetime.timedelta(days=ttl + 1)

    expired = pds.build_check_report("kling-3.0", project=tmp_path, today=beyond_ttl)
    assert expired["profile_status"] == "expired"
    assert expired["facts_status"] == "fresh"
    assert expired["fetch_required"] is True

    fresh = pds.build_check_report("kling-3.0", project=tmp_path, today=datetime.date.fromisoformat(pinned))
    assert fresh["profile_status"] == "fresh"
    assert fresh["fetch_required"] is False


def test_w15_07_model_prompt_adapter_compile_and_compare(tmp_path: Path):
    vpr, side, refplan = _sample_ir()
    pdir = tmp_path / "06_prompt"
    pdir.mkdir()
    (pdir / "VPR-01.md").write_text(vpr, encoding="utf-8")
    (pdir / "VPR-01.map.json").write_text(json.dumps(side), encoding="utf-8")
    (pdir / "VPR-01.refplan.json").write_text(json.dumps(refplan), encoding="utf-8")

    cli = str(ROOT / "scripts/model_prompt_adapter.py")
    p_comp = subprocess.run([sys.executable, cli, "compile", "--project", str(tmp_path), "--model", "kling-3.0", "--json"], capture_output=True, text=True)
    assert p_comp.returncode == 0, p_comp.stderr
    assert (tmp_path / "model-adapter-manifest-v1.json").is_file()
    assert (pdir / "VPR-01.kling-3.0.compiled.txt").is_file()
    assert (pdir / "VPR-01.kling-3.0.payload.json").is_file()

    p_cmp = subprocess.run([sys.executable, cli, "compare", "--project", str(tmp_path), "--json"], capture_output=True, text=True)
    assert p_cmp.returncode == 0, p_cmp.stderr
    data = json.loads(p_cmp.stdout)
    assert len(data["models"]) >= 8


def test_w15_08_generation_manifest_freeze_with_target_model(project: Path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import generation_manifest as gm

    manifest = single_gen(project)
    out = gm.freeze_gmf(
        project,
        manifest,
        batch_check=clean_batch,
        target_model="kling-3.0",
    )
    assert out["ok"] is True
    gmf_data = json.loads((project / "generation-manifest-v1.json").read_text(encoding="utf-8"))
    assert gmf_data["target_model"] == "kling-3.0"
    assert gmf_data["model_profile_sha256"]
    assert gm.verify_gmf(project) == []
