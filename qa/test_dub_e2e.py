"""B5: R-DUB-LOCALIZE chain — rights gates, alignment proposals, real ffmpeg mix + loudness QA."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "scripts/dub_localize.py")]


def cli(*args) -> subprocess.CompletedProcess:
    return subprocess.run([*CLI, *[str(a) for a in args]], capture_output=True, text=True, timeout=600)


def plan(**overrides) -> dict:
    base = {
        "version": 1, "source": "owned-video.mp4", "target_language": "en",
        "rights_confirmed": True, "voice_consent_confirmed": True,
        "speakers": [{"speaker_id": "CHR-01", "consent": "explicit", "voice_backend": "typecast"}],
        "backend": {"selection": "optional_adapter", "status": "approved"},
        "qa": {"loudness": True, "timing_alignment": True, "translation_review": True},
    }
    base.update(overrides)
    return base


@pytest.fixture()
def valid_plan(tmp_path: Path) -> Path:
    path = tmp_path / "localization_plan.json"
    path.write_text(json.dumps(plan()))
    return path


@pytest.fixture()
def original(tmp_path: Path) -> Path:
    out = tmp_path / "original.mp4"
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=10:duration=8",
        "-f", "lavfi", "-i", "sine=frequency=220:duration=8",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out),
    ], capture_output=True, check=True)
    return out


@pytest.fixture()
def wavs(tmp_path: Path) -> Path:
    d = tmp_path / "wavs"
    d.mkdir()
    for uid, freq, dur in (("u1", 660, 1.8), ("u2", 550, 2.2)):
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={dur}",
                        "-ar", "48000", str(d / f"{uid}.wav")], capture_output=True, check=True)
    return d


def units_file(tmp_path: Path) -> Path:
    data = {"version": 1, "units": [
        {"unit_id": "u1", "speaker_id": "CHR-01", "source_start": 1.0, "source_end": 3.0, "target_text": "hello there"},
        {"unit_id": "u2", "speaker_id": "CHR-01", "source_start": 4.0, "source_end": 6.5, "target_text": "this is the second line"},
    ]}
    path = tmp_path / "translation_units.json"
    path.write_text(json.dumps(data))
    return path


# ---- gates ----

def test_validate_passes_for_valid_plan(valid_plan: Path):
    done = cli("validate", valid_plan)
    assert done.returncode == 0, done.stdout + done.stderr


def test_no_rights_no_execution(tmp_path: Path, original: Path, wavs: Path):
    bad = tmp_path / "bad_plan.json"
    bad.write_text(json.dumps(plan(rights_confirmed=False)))
    units = units_file(tmp_path)
    done = cli("align", bad, units, "--wav-dir", wavs, "--out", tmp_path / "al.json")
    assert done.returncode == 2
    assert "rights" in (done.stderr + done.stdout).lower()


def test_no_voice_consent_no_execution(tmp_path: Path):
    bad = tmp_path / "bad_plan.json"
    bad.write_text(json.dumps(plan(voice_consent_confirmed=False)))
    done = cli("validate", bad)
    assert done.returncode == 2 and "voice consent" in done.stdout + done.stderr


# ---- translation units ----

def test_units_validator_catches_overlap_and_empty_text(tmp_path: Path):
    sys.path.insert(0, str(ROOT / "scripts"))
    from dub_localize import validate_translation_units
    bad = {"version": 1, "units": [
        {"unit_id": "u1", "speaker_id": "a", "source_start": 0.0, "source_end": 5.0, "target_text": "x"},
        {"unit_id": "u2", "speaker_id": "a", "source_start": 4.0, "source_end": 6.0, "target_text": "y"},
    ]}
    assert any("overlap" in e for e in validate_translation_units(bad))
    empty = {"version": 1, "units": [
        {"unit_id": "u1", "speaker_id": "a", "source_start": 0.0, "source_end": 1.0, "target_text": "  "}]}
    assert any("target_text" in e for e in validate_translation_units(empty))


# ---- align + mix + qa E2E ----

def test_full_dub_chain_with_real_mix(valid_plan: Path, original: Path, wavs: Path, tmp_path: Path):
    units = units_file(tmp_path)
    align_out = tmp_path / "alignment.json"
    done = cli("align", valid_plan, units, "--wav-dir", wavs, "--out", align_out)
    assert done.returncode == 0, done.stderr
    alignment = json.loads(align_out.read_text())
    u1 = alignment["placements"][0]
    assert u1["status"] == "measured"
    assert u1["measured_duration_s"] == pytest.approx(1.8, abs=0.1)
    assert u1["placement"]["approved"] is False, "placements are never auto-approved"
    # u1: 1.8s wav in a 2.0s slot -> ratio 0.9, no overrun proposal; u2: 2.2/2.5 same ballpark
    for placement in alignment["placements"]:
        assert not any(p["action"] == "retime" and p.get("atempo", 1) > 1.3 for p in placement["proposals"])

    mixed = tmp_path / "dubbed.mp4"
    done = cli("mix", valid_plan, original, align_out, "--wav-dir", wavs, "--out", mixed)
    assert done.returncode == 0, done.stderr
    assert mixed.is_file() and mixed.stat().st_size > 1000
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json",
                            str(mixed)], capture_output=True, text=True)
    duration = float(json.loads(probe.stdout)["format"]["duration"])
    assert 7.0 < duration < 9.0

    done = cli("qa", valid_plan, mixed, "--target-lufs", "-16")
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout)
    assert report["verdict"] in ("PASS", "FAIL")
    assert "integrated_lufs" in report and "true_peak_dbfs" in report
    assert isinstance(report["problems"], list)


def test_align_flags_overrun_units(valid_plan: Path, wavs: Path, tmp_path: Path):
    data = {"version": 1, "units": [
        {"unit_id": "u1", "speaker_id": "CHR-01", "source_start": 0.0, "source_end": 1.0, "target_text": "overrun"}]}
    units = tmp_path / "overrun_units.json"
    units.write_text(json.dumps(data))
    out = tmp_path / "al_over.json"
    done = cli("align", valid_plan, units, "--wav-dir", wavs, "--out", out)
    assert done.returncode == 0, done.stderr
    placement = json.loads(out.read_text())["placements"][0]
    assert placement["ratio"] > 1.05
    actions = [p["action"] for p in placement["proposals"]]
    assert "retime" in actions and "split_or_trim" in actions, "beyond the atempo cap, split/trim must be offered"
