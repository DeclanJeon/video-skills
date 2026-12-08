"""B2: external backend registry/probe contract and ffmpeg-silence canonical adapter."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from backends import heavy_local_violations, load_registry, probe_all  # noqa: E402
from backends.analysis import detect_silences, detect_scenes, silence_document, transcribe_words  # noqa: E402

pytestmark = pytest.mark.skipif(not subprocess.run(["which", "ffmpeg"], capture_output=True).stdout,
                                reason="ffmpeg required")


def test_registry_loads_and_tiers_are_valid():
    backends = load_registry()
    names = [b.name for b in backends]
    assert "ffmpeg-silence" in names and "typecast" in names and "voxcpm2-colab" in names
    assert len(names) == len(set(names)), "backend names must be unique"


def test_heavy_inference_never_local():
    assert heavy_local_violations() == []


def test_mimvox_is_omitted_with_reason():
    backend = {b.name: b for b in load_registry()}["mimvox"]
    assert backend.status == "omitted"
    assert "license" in backend.omission_reason or "라이선스" in (backend.omission_reason or "") or "commercial" in backend.omission_reason
    assert backend.probe()["available"] is False


def test_probe_all_schema_and_graceful_absence():
    for report in probe_all():
        assert {"name", "available", "status", "tier"} <= set(report)
        assert isinstance(report["available"], bool)
    missing = [r for r in probe_all() if not r["available"] and r["status"] == "active" and not r["canonical"]]
    for report in missing:
        assert "fallback" in report, "optional-but-missing adapters must explain the degraded path"


def _sine_with_gaps(path: Path) -> None:
    """2s tone, 2s silence, 2s tone, 2s silence, 2s tone — a deterministic silence fixture."""
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i",
        "aevalsrc='sin(440*2*PI*t)*(lt(t,2)+gte(t,4)*lt(t,6)+gte(t,8))':s=16000:d=10",
        str(path),
    ], capture_output=True, check=True)


def test_ffmpeg_silence_detection_finds_fixture_gaps(tmp_path: Path):
    wav = tmp_path / "fixture.wav"
    _sine_with_gaps(wav)
    proposals = detect_silences(wav, noise_db=-40.0, min_silence_s=1.0)
    assert len(proposals) == 2, f"expected the 2s-4s and 6s-8s gaps, got {proposals}"
    first, second = proposals
    assert 1.5 < first["start"] < 2.5 and 3.5 < first["end"] < 4.5
    assert 5.5 < second["start"] < 6.5 and 7.5 < second["end"] < 8.5
    for proposal in proposals:
        assert proposal["adopted"] is False, "silence spans are proposals, never auto-adopted"


def test_silence_document_is_proposal_only(tmp_path: Path):
    doc = silence_document(Path("in.mp4"), [], noise_db=-35.0, min_silence_s=0.5)
    assert doc["adopted"] is False and "proposals only" in doc["note"]


def test_scene_detection_degrades_gracefully(tmp_path: Path):
    wav = tmp_path / "fixture.wav"
    _sine_with_gaps(wav)
    doc = detect_scenes(wav)
    assert doc["version"] == 1 and doc["scenes"]
    if doc["degraded"]:
        assert doc["degraded_reason"], "degraded mode must state why"


def test_transcript_unavailable_is_explicit_not_silent(tmp_path: Path):
    wav = tmp_path / "fixture.wav"
    _sine_with_gaps(wav)
    doc = transcribe_words(wav)
    assert doc["version"] == 1
    if not doc["available"]:
        assert doc["reason"], "an unavailable transcript must say why — never silent absence"


def test_heavy_whisper_model_refused_locally(tmp_path: Path):
    doc = transcribe_words(tmp_path / "x.wav", model_size="large-v3")
    assert doc["available"] is False and "remote-gpu" in doc["reason"]


def test_whisperx_registry_uses_colab_probe():
    wx = {b.name: b for b in load_registry()}["whisperx"]
    assert wx.tier == "remote-gpu"
    assert wx.probe_type == "command" and wx.probe_target == "colab"


def test_whisperx_colab_batch_job_and_normalization(tmp_path: Path):
    import json
    from backends.analysis import build_whisperx_colab_job, load_whisperx_words, transcribe_words_auto

    a1 = tmp_path / "source.wav"
    a2 = tmp_path / "ref1.wav"
    a1.write_bytes(b"RIFF0000")
    a2.write_bytes(b"RIFF0000")

    plan = build_whisperx_colab_job(tmp_path, [a1, a2], language="en", session_name="wx-test")
    assert plan["format"] == "colab-job/1"
    assert plan["backend"] == "whisperx-colab"
    assert plan["batch_size"] == 2
    assert (tmp_path / "whisperx_colab" / "colab_worker.py").is_file()
    assert (tmp_path / "whisperx_colab" / "launch.py").is_file()
    assert "Popen" in (tmp_path / "whisperx_colab" / "launch.py").read_text(encoding="utf-8")
    assert (tmp_path / "whisperx_colab" / "manifest.json").is_file()
    assert (tmp_path / "whisperx_colab" / "colab-job.json").is_file()
    cmds = " ".join(s["cmd"] for s in plan["steps"])
    assert "colab new -s wx-test --gpu T4" in cmds
    assert "colab ls /content/out -s wx-test" in cmds and "colab stop -s wx-test" in cmds

    raw_wx = tmp_path / "source.words.json"
    raw_wx.write_text(json.dumps({
        "language": "en",
        "word_segments": [
            {"word": "Hello", "start": 0.12, "end": 0.45, "score": 0.91},
            {"word": "world.", "start": 0.50, "end": 0.92, "score": 0.88},
        ],
    }), encoding="utf-8")
    norm = load_whisperx_words(raw_wx)
    assert norm["backend"] == "whisperx-colab" and norm["timing_granularity"] == "word"
    assert len(norm["words"]) == 2 and norm["words"][0]["word"] == "Hello"

    auto_wx = transcribe_words_auto(a1, whisperx_words_path=raw_wx)
    assert auto_wx["available"] is True and auto_wx["backend"] == "whisperx-colab"

    auto_none = transcribe_words_auto(a1)
    assert auto_none["version"] == 1
    if not auto_none["available"]:
        assert "build_whisperx_colab_job" in auto_none["reason"]
