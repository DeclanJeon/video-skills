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
