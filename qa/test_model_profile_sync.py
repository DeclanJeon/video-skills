"""DES-102 Q6: Ensure prompt-profiles, provider-doc-registry, families.yaml, and prompt_dialects stay in sync."""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
PRE_SCRIPTS = REPO_ROOT / "video-preproduction-skills" / "scripts"
if str(PRE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PRE_SCRIPTS))

from cp2 import model_fit as mfit  # noqa: E402
from cp2.prompt_dialects import render_slot_mappings  # noqa: E402


def test_every_registered_provider_profile_exists_and_follows_schema() -> None:
    schema = yaml.safe_load((REPO_ROOT / "references/prompt-profiles/_schema.yaml").read_text(encoding="utf-8"))
    reg = yaml.safe_load((REPO_ROOT / "references/provider-doc-registry.yaml").read_text(encoding="utf-8"))
    req_keys = set(schema["required_keys"])
    allowed_neg = set(schema["allowed_negative_modes"])

    for prov in reg["providers"]:
        ppath = REPO_ROOT / prov["prompt_profile"]
        assert ppath.is_file(), f"missing profile: {ppath}"
        prof = yaml.safe_load(ppath.read_text(encoding="utf-8"))
        missing = req_keys - set(prof.keys())
        assert not missing, f"{ppath.name} missing keys: {missing}"
        assert prof["negative_prompt_mode"] in allowed_neg, f"{ppath.name}: invalid negative_prompt_mode"
        assert set(prov["models"]) <= set(prof["models"]), f"{prov['id']}: registry/profile model mismatch"


def test_core_active_models_resolve_non_generic_specs() -> None:
    for mid, expected_dialect in (
        ("seedance-2.6-flash", "seedance"),
        ("veo-3.1", "flow_r2v"),
        ("kling-4.0", "kling"),
        ("kling-3.0", "kling"),
        ("grok-video-v15", "grok"),
        ("wan-3.0", "wan"),
        ("runway-gen4.5", "runway"),
    ):
        fit = mfit.resolve_fit(mid)
        assert fit["dialect"] == expected_dialect, (mid, fit)
        assert fit["max_duration_s"] is not None and fit["max_duration_s"] > 0, (mid, fit)
        assert fit["max_prompt_chars"] is not None and fit["max_prompt_chars"] > 0, (mid, fit)


def test_grok_tag_base_zero_synced_between_families_and_dialects() -> None:
    fams = yaml.safe_load((REPO_ROOT / "references/model-cards/families.yaml").read_text(encoding="utf-8"))
    assert fams["families"]["grok"]["writer"]["tag_base"] == 0
    assert fams["families"]["grok"]["writer"]["tag"] == "<{TYPE}_{n}>"
    lines = render_slot_mappings({"references": [{"ref": "CHR-01", "label": "Lead", "slot_index": 1}]}, None, dialect="grok")
    assert any("<IMAGE_0>" in ln for ln in lines)
