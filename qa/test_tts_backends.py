"""B4: TTS backend contract — consent gates, prepare/record pattern, colab worker safety."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from backends.tts import (alignment_from_typecast, build_voxcpm2_colab_job,  # noqa: E402
                          prepare_typecast_call, validate_tts_job)


def job(**overrides) -> dict:
    base = {
        "format": "tts-job/1", "job_id": "TTS-01", "backend": "typecast",
        "voice": {"speaker_id": "CHR-01", "consent": "explicit"},
        "units": [{"unit_id": "u1", "text": "안녕하세요", "emotion_tag": "calm", "target_duration_s": 2.0}],
        "output": {"sample_rate": 48000, "channels": 1, "format": "wav"},
        "approval": {"statement": "응, 생성해", "at": "2026-12-08T00:00:00+09:00"},
    }
    base.update(overrides)
    return base


def test_valid_typecast_job_passes():
    assert validate_tts_job(job()) == []


def test_no_consent_no_synthesis():
    bad = job()
    bad["voice"] = {"speaker_id": "CHR-01", "consent": "assumed"}
    assert any("consent" in e for e in validate_tts_job(bad))


def test_mimvox_is_not_a_valid_backend():
    assert any("mimvox is omitted" in e for e in validate_tts_job(job(backend="mimvox")))


def test_voxcpm2_requires_full_weights_sha256():
    bad = job(backend="voxcpm2-colab")
    bad["voice"]["reference_sha256"] = "a" * 64
    errors = validate_tts_job(bad)
    assert any("weights_sha256" in e for e in errors)
    bad["weights_sha256"] = "f7f964cf"  # truncated prefix is not verification
    assert any("weights_sha256" in e for e in validate_tts_job(bad))
    bad["weights_sha256"] = "b" * 64
    assert validate_tts_job(bad) == []


def test_typecast_prepare_is_idempotent_no_duplicate_jobs(tmp_path: Path):
    first = prepare_typecast_call(tmp_path, job())
    second = prepare_typecast_call(tmp_path, job())
    assert first["packet_sha256"] == second["packet_sha256"]
    assert len(list((tmp_path / "tts").glob("*.call.json"))) == 1


def test_alignment_conversion_removes_whisper_dependency():
    response = {"words": [{"start": 0.0, "end": 0.4, "word": "안녕"}, {"start": 0.5, "end": 1.0, "word": "하세요"}]}
    doc = alignment_from_typecast(response)
    assert doc["backend"] == "typecast" and doc["available"] is True
    assert doc["words"][1]["start"] == 0.5
    segmented = {"segments": [{"words": [{"start": 2.0, "end": 2.5, "text": "다음"}]}]}
    assert alignment_from_typecast(segmented)["words"][0]["word"] == "다음"
    with pytest.raises(ValueError):
        alignment_from_typecast({"words": []})


def test_colab_job_embeds_locked_safety_patterns(tmp_path: Path):
    voxjob = job(backend="voxcpm2-colab")
    voxjob["voice"]["reference_sha256"] = "a" * 64
    voxjob["weights_sha256"] = "b" * 64
    plan = build_voxcpm2_colab_job(tmp_path, voxjob)
    steps = json.dumps(plan["steps"], ensure_ascii=False)
    assert "--gpu T4" in steps
    assert "Popen" in steps or "ASYNC" in steps
    assert any("resubmit" in item for item in plan["never"])
    worker = (tmp_path / "tts" / "TTS-01" / "colab_worker.py").read_text()
    assert "sha256" in worker and "refusing to synthesize" in worker
    assert "manual chunk reassembly is forbidden" in worker
