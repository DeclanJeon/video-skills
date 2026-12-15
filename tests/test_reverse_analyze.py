"""Tests for scripts/reverse_analyze.py (DES-65 canonical analyzer + review-check)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "reverse_analyze.py"
SHEET_SCRIPT = ROOT / "scripts" / "video_contact_sheet.py"

TOP_KEYS = {
    "schema", "id", "label", "source", "meta", "audio", "asr", "shots",
    "rhythm", "pace_cuts_per_30s", "energy_5s", "thirds", "size_mix",
    "color", "motion", "audio_curves", "frames_measured",
}
SHOT_KEYS = {
    "i", "start", "end", "dur", "luma", "contrast", "sat", "warm",
    "motion", "pan", "face_ratio", "size_proxy", "speech", "mean_db",
    "words", "wpm_equiv",
}
AUDIO_NUMERIC = (
    "silence_ratio", "voiced_ratio", "mean_db", "max_db", "dynamic_range_db",
    "onset_rate_per_min", "tempo_bpm_estimate", "voice_band_ratio",
    "spectral_centroid_hz", "speech_modulation_index",
)


def _require_tools() -> None:
    missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing:
        pytest.fail(
            "reverse_analyze tests require ffmpeg/ffprobe on PATH; missing: "
            + ", ".join(missing)
        )


def _make_two_shot_mp4(path: Path, *, with_audio: bool = True) -> None:
    _require_tools()
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", "color=c=navy:s=160x90:d=2:r=10",
        "-f", "lavfi", "-i", "color=c=yellow:s=160x90:d=2:r=10",
    ]
    if with_audio:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:duration=4"]
    cmd += [
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
        "-map", "[v]",
    ]
    if with_audio:
        cmd += ["-map", "2:a", "-c:a", "aac", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        pytest.fail(f"ffmpeg fixture creation failed: {res.stderr[-400:]}")


def _run(args, *, env=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, check=False, env=env,
    )


def test_analyze_two_shots_audio_schema_and_temp_cleanup(tmp_path: Path):
    mp4 = tmp_path / "fixture.mp4"
    _make_two_shot_mp4(mp4, with_audio=True)
    tmp_root = tmp_path / "tmp"
    tmp_root.mkdir()
    out_json = tmp_path / "analysis" / "fixture.json"
    out_md = tmp_path / "analysis" / "fixture.md"

    res = _run([
        "analyze", str(mp4), "--id", "fixture", "--label", "corpus",
        "--out", str(out_json), "--summary-md", str(out_md),
        "--tmp-dir", str(tmp_root), "--asr-model", "none",
    ])
    assert res.returncode == 0, res.stderr
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert TOP_KEYS <= set(data)
    assert data["schema"] == "reverse-analysis-v1"
    assert data["id"] == "fixture"
    assert data["label"] == "corpus"
    assert data["rhythm"]["shot_count"] >= 2
    assert len(data["shots"]) == data["rhythm"]["shot_count"]
    for shot in data["shots"]:
        assert SHOT_KEYS <= set(shot)
    assert data["audio"]["measured"] is True
    assert data["audio"]["mean_db"] is not None
    assert isinstance(data["audio_curves"]["loudness_db_per_s"], list)
    assert len(data["audio_curves"]["loudness_db_per_s"]) >= 4
    assert data["asr"]["model"] is None
    assert data["asr"]["segments"] is None
    assert data["frames_measured"] >= 20
    assert out_md.is_file()
    assert "frame-level reverse-analysis" in out_md.read_text(encoding="utf-8")
    assert list(tmp_root.iterdir()) == []
    assert not any(p.name.startswith(("va_", "sheet_")) for p in tmp_root.iterdir())


def test_analyze_no_audio_and_missing_face_model_degrades_to_unmeasured(tmp_path: Path):
    mp4 = tmp_path / "silent.mp4"
    _make_two_shot_mp4(mp4, with_audio=False)
    tmp_root = tmp_path / "tmp"
    tmp_root.mkdir()
    out_json = tmp_path / "silent.json"
    missing_model = tmp_path / "no_such_yunet.onnx"

    res = _run([
        "analyze", str(mp4), "--id", "silent", "--out", str(out_json),
        "--tmp-dir", str(tmp_root), "--asr-model", "none",
        "--face-model", str(missing_model),
    ])
    assert res.returncode == 0, res.stderr
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["rhythm"]["shot_count"] >= 2
    assert data["audio"]["measured"] is False
    for key in AUDIO_NUMERIC:
        assert data["audio"][key] is None, key
    assert data["audio_curves"]["loudness_db_per_s"] is None
    assert all(s["face_ratio"] is None for s in data["shots"])
    assert all(s["size_proxy"] == "unmeasured" for s in data["shots"])
    assert data["size_mix"] == {"unmeasured": data["rhythm"]["shot_count"]}
    assert list(tmp_root.iterdir()) == []


def test_analyze_default_asr_none_does_not_import_whisper(tmp_path: Path):
    mp4 = tmp_path / "fixture_no_asr.mp4"
    _make_two_shot_mp4(mp4, with_audio=True)
    blocker = tmp_path / "blocker"
    blocker.mkdir()
    (blocker / "whisper.py").write_text(
        'raise ImportError("whisper must not be imported for --asr-model none")\n',
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(blocker)
    out_json = tmp_path / "no_asr.json"
    res = _run([
        "analyze", str(mp4), "--id", "no_asr", "--out", str(out_json),
        "--tmp-dir", str(tmp_path / "tmp"),
    ], env=env)
    assert res.returncode == 0, res.stderr
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["asr"]["segments"] is None


def test_analyze_asr_model_unavailable_exits_2_without_partial_json(tmp_path: Path):
    mp4 = tmp_path / "fixture_asr.mp4"
    _make_two_shot_mp4(mp4, with_audio=True)
    blocker = tmp_path / "blocker"
    blocker.mkdir()
    (blocker / "whisper.py").write_text('raise ImportError("blocked")\n', encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(blocker)
    tmp_root = tmp_path / "tmp"
    tmp_root.mkdir()
    out_json = tmp_path / "asr_should_not_exist.json"
    res = _run([
        "analyze", str(mp4), "--id", "asr", "--out", str(out_json),
        "--tmp-dir", str(tmp_root), "--asr-model", "tiny.en",
    ], env=env)
    assert res.returncode == 2
    assert "ASR_MODEL_UNAVAILABLE" in res.stderr
    assert not out_json.exists()
    assert list(tmp_root.iterdir()) == []


def test_review_check_accepts_normalized_markers_and_rejects_ep02_without_banner(tmp_path: Path):
    study = tmp_path / "study"
    analysis = study / "analysis"
    reviews = study / "reviews"
    sheets = study / "sheets"
    analysis.mkdir(parents=True)
    reviews.mkdir(parents=True)
    sheets.mkdir(parents=True)
    analysis_data = {
        "schema": "reverse-analysis-v1", "id": "r1", "label": "corpus",
    }
    (analysis / "r1.json").write_text(json.dumps(analysis_data), encoding="utf-8")
    # Symlink duplicate must not double-count corpus coverage.
    (analysis / "corpus").mkdir()
    (analysis / "corpus" / "r1.json").symlink_to(analysis / "r1.json")

    rule_lines = [
        "1. Rule one. (O; [OBS] evidence)",
        "2. Rule two. (P, [OBS])",
        "3. Rule three. (P / [OBS])",
        "4. Rule four. (O · [OBS])",
        "5. Rule five. (confidence P · [OBS])",
        "6. Rule six. — Confidence O [OBS]",
        "7. Rule seven. — P [OBS]",
        "8. Rule eight. **I** [OBS]",
        "9. Rule nine. (O) [OBS]",
    ]
    baseline_banner = (
        "> **[정정] §11 기준선 정본:** 자사 6편 median = ASL 2.70s, "
        "`<2.5s` 0.500, cuts/min 22.24, `cu_share` 0.841. "
        "EP02 단일 값(ASL ~3.6s)은 비교 기준이 아니다."
    )
    review_text = "\n".join([
        "# r1 review",
        "## Coverage",
        "- frames seen: 36 frames — 10 frames @0.5s + 26 frames evenly spaced [OBS]",
        "- unseen intervals: between sampled timestamps [OBS]",
        "- audio: not listened (metrics only) [OBS]",
        "- transcript: none [OBS]",
        "[OBS] [INF] [CRE]",
        "## 10. Transferable rules",
        *rule_lines,
        "## 11. Gap notes (baseline ASL 3.6s, 22 shots/80s)",
        baseline_banner,
        "- note [OBS]",
    ]) + "\n"
    (reviews / "r1.md").write_text(review_text, encoding="utf-8")

    dur = 12.0
    times = [round(i * 0.5, 2) for i in range(10)] + [
        round(5.0 + i * (dur - 5.0 - 0.2) / 25, 2) for i in range(26)
    ]
    manifest = {
        "schema": "reverse-sheet-manifest-v1", "id": "r1", "label": "corpus",
        "source_analysis": "analysis/r1.json", "image": "sheets/r1.jpg",
        "duration_s": dur, "frame_count": 36, "timestamps_s": times,
        "hook_dense": {"count": 10, "interval_s": 0.5, "start_s": 0.0, "end_s": 4.5},
        "remainder": {"count": 26, "start_s": 5.0, "end_s": dur - 0.2},
        "grid": {"cols": 6, "rows": 6},
        "algorithm": (
            "reverse36-v1: 0.0-4.5s 0.5s 10 frames + 26 evenly spaced "
            "5.0..duration-0.2; no 5.0 duplicate"
        ),
    }
    (sheets / "r1.jpg").write_bytes(b"jpg")
    (sheets / "r1.json").write_text(json.dumps(manifest), encoding="utf-8")

    res = _run([
        "review-check", "--analysis-dir", str(analysis),
        "--reviews-dir", str(reviews), "--sheets-dir", str(sheets),
        "--expect", "corpus=1,own=0", "--json",
    ])
    assert res.returncode == 0, res.stdout + res.stderr
    payload = json.loads(res.stdout)
    assert payload["ok"] is True
    assert payload["analysis_count"] == 1
    assert payload["sheets_count"] == 1
    assert payload["found"]["corpus"] == 1
    assert payload["violations"] == []

    # Removing the correction banner while citing EP02 must fail.
    bad = review_text.replace(baseline_banner, "> baseline: ASL 2.70s <2.5s 0.500 22.24 cu_share 0.841")
    (reviews / "r1.md").write_text(bad, encoding="utf-8")
    res2 = _run([
        "review-check", "--analysis-dir", str(analysis),
        "--reviews-dir", str(reviews), "--sheets-dir", str(sheets),
        "--expect", "corpus=1,own=0", "--json",
    ])
    assert res2.returncode == 1
    payload2 = json.loads(res2.stdout)
    assert any(v["code"] == "EP02_BASELINE" for v in payload2["violations"])
