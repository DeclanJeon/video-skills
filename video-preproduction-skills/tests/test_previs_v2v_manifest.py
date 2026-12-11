"""DES-35 §10: previs-v2v-1 manifest build and validation."""
import copy
import json

import pytest

from previs_v2v.manifest import SCHEMA, build_manifest, sha256_file, validate_manifest


@pytest.fixture
def made(tmp_path):
    (tmp_path / "spec.json").write_text('{"cam": 1}', encoding="utf-8")
    (tmp_path / "plate_C03.mp4").write_bytes(b"plate-bytes")
    (tmp_path / "v2v_C03.mp4").write_bytes(b"v2v-bytes")
    (tmp_path / "compare.png").write_bytes(b"png")
    m = build_manifest(
        cut="S01-C03",
        previs_ref="CAM-03@v2",
        spec_path=tmp_path / "spec.json",
        plate_path=tmp_path / "plate_C03.mp4",
        plate_meta={"engine": "BONEDRY", "renderer": "plateforge sha256:abc", "w": 1280, "h": 720,
                    "fps": 24, "frames": 120, "render_host": "local"},
        v2v={"tool": "gflow video edit", "gflow_version": "0.112.0", "model": "omni-1.2-flash",
             "resolution": "720p", "aspect": "16:9", "prompt_sha256": "a" * 64, "refs": [],
             "max_credits": 100, "credits_before": 6900, "credits_after": 6870, "attempts": 1,
             "output": {"path": tmp_path / "v2v_C03.mp4"}},
        camera_qa={"auto": "auto_pass", "auto_metrics": {}, "visual_evidence": "compare.png",
                   "verdict": "PASS", "adds_background": True},
        audio_stripped=True,
        base=tmp_path,
    )
    return tmp_path, m


def codes(m, base):
    return {f["code"] for f in validate_manifest(m, base=base)}


def test_build_manifest_roundtrip_validates_clean(made):
    base, m = made
    assert m["schema"] == SCHEMA == "previs-v2v-1"
    assert m["plate"]["sha256"] == sha256_file(base / "plate_C03.mp4")
    assert m["v2v"]["output"]["path"] == "v2v_C03.mp4"  # relative, no absolute home paths
    assert validate_manifest(m, base=base) == []
    json.dumps(m)  # serializable


def test_pass_with_existing_evidence_is_clean(made):
    base, m = made
    assert "PVM03" not in codes(m, base)


def test_pvm01_schema_and_required_keys(made):
    base, m = made
    bad = copy.deepcopy(m); bad["schema"] = "x"
    assert "PVM01" in codes(bad, base)
    bad = copy.deepcopy(m); del bad["plate"]["sha256"]
    assert "PVM01" in codes(bad, base)


def test_pvm02_audio_not_stripped(made):
    base, m = made
    m["audio_stripped"] = False
    assert "PVM02" in codes(m, base)


def test_pvm03_pass_needs_visual_evidence_file(made):
    base, m = made
    no_path = copy.deepcopy(m); no_path["camera_qa"]["visual_evidence"] = None
    assert "PVM03" in codes(no_path, base)
    missing = copy.deepcopy(m); missing["camera_qa"]["visual_evidence"] = "nope.png"
    assert "PVM03" in codes(missing, base)
    auto_only = copy.deepcopy(m); auto_only["camera_qa"].update(auto="auto_pass", visual_evidence="")
    assert "PVM03" in codes(auto_only, base)


def test_pvm04_fallback_requires_attempts(made):
    base, m = made
    m["fallback_from"] = "previs_v2v"
    del m["v2v"]["attempts"]
    assert "PVM04" in codes(m, base)


def test_pvm05_hash_mismatch_and_missing_file(made):
    base, m = made
    (base / "plate_C03.mp4").write_bytes(b"tampered")
    assert "PVM05" in codes(m, base)
    (base / "v2v_C03.mp4").unlink()
    found = [f for f in validate_manifest(m, base=base) if f["code"] == "PVM05"]
    assert len(found) == 2
