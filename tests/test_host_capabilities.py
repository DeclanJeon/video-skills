"""DES-94 W17: host-specific video-reference capability evidence."""
import json
import sys
from pathlib import Path

import pytest
import yaml
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import host_capabilities as hc  # noqa: E402


def test_reference_capabilities_are_unique_exact_and_cross_bound():
    rows = hc.load_capabilities()
    assert rows
    assert len({(row["host"], row["target_model"]) for row in rows}) == len(rows)
    hf = hc.resolve_capability("higgsfield", "hf_mult_motion_control", rows)
    assert hf["prompt_card"] == "hf_mult_motion_control"
    assert hf["video_reference_semantics"] == "edit_source"
    assert hf["max_video_refs"] == 1
    assert hf["max_image_refs"] == 49
    assert hf["reference_order_semantics"] == "modality_namespaces"
    assert hf["verified"] is False
    newtake = hc.resolve_capability("newtake", "seedance_2_6_flash", rows)
    assert newtake["video_reference_semantics"] == "guided_reference"
    assert newtake["max_video_refs"] == 5
    assert newtake["max_image_refs"] == 10
    assert newtake["duration"]["min_s"] == 4
    assert newtake["duration"]["max_s"] == 30
    assert newtake["verified"] is False
    happy = hc.resolve_capability("newtake", "happywan", rows)
    assert happy["prompt_card"] == "happy_wan"
    assert happy["video_reference_semantics"] == "guided_reference"
    assert happy["evidence_level"] == "local_verified"
    assert happy["verified"] is True
    assert happy["max_video_refs"] == 10
    assert happy["max_image_refs"] == 50
    assert happy["duration"]["min_s"] == 2
    assert happy["duration"]["max_s"] == 45
    assert happy["credit_cost"] == "unknown"
    assert happy["reference_order_semantics"] == "unknown"
    assert "2026-12-25-des94-happywan-guided-pilot" in happy["evidence"]
    fake = hc.resolve_capability("fake", "fixture-edit", rows)
    assert fake["evidence_level"] == "local_verified"
    assert fake["verified"] is True


def test_seedance_2_6_is_not_invented_without_exact_newtake_host_data():
    rows = hc.load_capabilities()
    with pytest.raises(KeyError, match="no host capability"):
        hc.resolve_capability("newtake", "seedance_2_6", rows)


def _write_rows(tmp_path, rows):
    path = tmp_path / "capabilities.yaml"
    path.write_text(yaml.safe_dump(rows, sort_keys=False), encoding="utf-8")
    return path


def _valid_row(**updates):
    row = {
        "host": "higgsfield",
        "target_model": "hf_mult_motion_control",
        "prompt_card": "hf_mult_motion_control",
        "generation_mode": "video_edit",
        "previs_usage": "source_edit",
        "video_reference_semantics": "edit_source",
        "evidence_level": "higgsfield_catalog",
        "verified": False,
        "source_video_required": True,
        "max_video_refs": 1,
        "max_image_refs": 49,
        "max_audio_refs": 0,
        "duration": {"policy": "inherits_source", "min_s": None, "max_s": None, "max_source_s": None},
        "aspects": [],
        "resolutions": ["480p", "720p", "1080p"],
        "native_audio": "unknown",
        "credit_cost": "unknown",
        "prompt_limit_chars": None,
        "reference_order_semantics": "modality_namespaces",
        "evidence": "references/model-cards/cards/hf_mult_motion_control.json",
    }
    row.update(updates)
    return row


def test_schema_rejects_duplicate_host_model_pair(tmp_path):
    path = _write_rows(tmp_path, [_valid_row(), _valid_row()])
    with pytest.raises(ValueError, match="duplicate host capability"):
        hc.load_capabilities(path)


def test_schema_rejects_unknown_keys_placeholders_and_bad_enums(tmp_path):
    row = _valid_row()
    row["unexpected"] = True
    path = _write_rows(tmp_path, [row])
    with pytest.raises(ValueError, match="unknown field"):
        hc.load_capabilities(path)

    row = _valid_row(target_model="<exact model>")
    path = _write_rows(tmp_path, [row])
    with pytest.raises(ValueError, match="placeholder"):
        hc.load_capabilities(path)

    row = _valid_row(video_reference_semantics="probably-guided")
    path = _write_rows(tmp_path, [row])
    with pytest.raises(ValueError, match="video_reference_semantics"):
        hc.load_capabilities(path)


def test_verified_rows_require_local_verified_evidence(tmp_path):
    row = _valid_row(verified=True, evidence_level="vendor_spec")
    path = _write_rows(tmp_path, [row])
    with pytest.raises(ValueError, match="local_verified"):
        hc.load_capabilities(path)


def test_prompt_card_binding_must_match_model_binding_table(tmp_path):
    row = _valid_row(prompt_card="hf_mult_motion_control_flash")
    path = _write_rows(tmp_path, [row])
    with pytest.raises(ValueError, match="model binding"):
        hc.load_capabilities(path)


def test_semantic_rows_must_declare_the_video_capacity_they_need(tmp_path):
    row = _valid_row(max_video_refs=0)
    path = _write_rows(tmp_path, [row])
    with pytest.raises(ValueError, match="max_video_refs"):
        hc.load_capabilities(path)

    row = _valid_row(video_reference_semantics="guided_reference", source_video_required=False)
    path = _write_rows(tmp_path, [row])
    with pytest.raises(ValueError, match="source_video_required"):
        hc.load_capabilities(path)


def test_negative_credit_cost_is_rejected(tmp_path):
    row = _valid_row(credit_cost=-1)
    path = _write_rows(tmp_path, [row])
    with pytest.raises(ValueError, match="credit_cost"):
        hc.load_capabilities(path)


def test_happywan_local_evidence_manifest_matches_committed_media():
    row = hc.resolve_capability("newtake", "happywan")
    evidence_path = ROOT / row["evidence"]
    assert evidence_path.is_file()
    manifest = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert manifest["format"] == "des94-w25-happywan-guided-pilot-evidence/1"
    assert manifest["target_model_exact_key"] == "happywan"
    assert manifest["credit_cost"] == "unknown"
    assert manifest["reference_order_semantics"] == "unknown"
    assert manifest["ids"]["generation_task"] == "20261225165703939617229"
    base = evidence_path.parent
    for rel, meta in manifest["files"].items():
        path = base / rel
        assert path.is_file(), rel
        assert sha256(path.read_bytes()).hexdigest() == meta["sha256"], rel
        assert path.stat().st_size == meta["bytes"], rel
