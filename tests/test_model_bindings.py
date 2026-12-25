"""DES-94 W12: explicit `(prompt_card, host) -> target_model` bindings."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import model_bindings as mb  # noqa: E402


def test_reference_bindings_are_unique_exact_and_resolvable():
    bindings = mb.load_bindings()
    assert mb.resolve_binding("hf_mult_motion_control", "higgsfield", bindings)["target_model"] == "hf_mult_motion_control"
    assert mb.resolve_binding("seedance_2_6_flash", "newtake", bindings)["target_model"] == "seedance_2_6_flash"
    happy = mb.resolve_binding("happy_wan", "newtake", bindings)
    assert happy["target_model"] == "happywan"
    assert happy["status"] == "verified"
    assert len({(b["prompt_card"], b["host"]) for b in bindings}) == len(bindings)
    for binding in bindings:
        assert binding["target_model"] and "<" not in binding["target_model"]
        assert binding["status"] in {"unverified", "verified", "unsupported"}
        assert binding["evidence"]


def test_binding_lookup_normalizes_host_alias_but_never_invents_a_missing_binding(tmp_path):
    path = tmp_path / "bindings.yaml"
    path.write_text(
        "- prompt_card: hf_mult_motion_control\n"
        "  host: higgsfield\n"
        "  target_model: hf_mult_motion_control\n"
        "  status: unverified\n"
        "  evidence: test\n",
        encoding="utf-8",
    )
    bindings = mb.load_bindings(path)
    assert mb.resolve_binding("hf-mult-motion-control", "higgsfield", bindings)["prompt_card"] == "hf_mult_motion_control"
    with pytest.raises(KeyError, match="no explicit model binding"):
        mb.resolve_binding("hf_mult_motion_control", "newtake", bindings)


def test_binding_schema_rejects_duplicate_pair_and_placeholder_target(tmp_path):
    path = tmp_path / "bindings.yaml"
    path.write_text(
        "- prompt_card: x\n  host: h\n  target_model: x\n  status: unverified\n  evidence: test\n"
        "- prompt_card: x\n  host: h\n  target_model: x\n  status: unverified\n  evidence: test\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate"):
        mb.load_bindings(path)
    path.write_text(
        "- prompt_card: x\n  host: h\n  target_model: '<newtake exact key>'\n  status: unverified\n  evidence: test\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="placeholder"):
        mb.load_bindings(path)
