"""B3: R-LONG-TO-SHORTS chain — real fixture end-to-end, approval gate, degraded fallback honesty."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "scripts/longform_to_shorts.py")]


def cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([*CLI, *[str(a) for a in args]], capture_output=True, text=True, timeout=600)


@pytest.fixture(scope="module")
def media(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """12s fixture: testsrc2 video + tone with silence gaps at 2-4s and 6-8s."""
    out = tmp_path_factory.mktemp("fixture") / "lecture.mp4"
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=10:duration=12",
        "-f", "lavfi", "-i", "aevalsrc='sin(440*2*PI*t)*(lt(t,2)+gte(t,4)*lt(t,6)+gte(t,8))':s=16000:d=12",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out),
    ], capture_output=True, check=True)
    return out


def test_ingest_refused_without_rights_confirmation(media: Path, tmp_path: Path):
    done = cli("analyze", media, "--out", tmp_path / "o1")
    assert done.returncode != 0
    assert "rights" in (done.stderr + done.stdout).lower()


def test_analyze_produces_des42_artifacts(media: Path, tmp_path: Path):
    out = tmp_path / "chain"
    done = cli("analyze", media, "--out", out, "--rights-confirmed",
               "--noise-db", "-40", "--min-silence-s", "1.0", "--target-duration-s", "5")
    assert done.returncode == 0, done.stderr
    analysis = out / "analysis"
    assert (analysis / "silence_proposals.json").is_file()
    assert (analysis / "scenes.json").is_file()
    assert (analysis / "highlight_proposals.json").is_file()
    # transcript: either words or an explicit unavailable document — never silent absence
    assert (analysis / "transcript.words.json").is_file() or (analysis / "transcript.unavailable.json").is_file()

    silences = json.loads((analysis / "silence_proposals.json").read_text())
    assert silences["adopted"] is False
    starts = [p["start"] for p in silences["proposals"]]
    assert any(1.5 < s < 2.5 for s in starts), f"fixture gap at 2s not detected: {starts}"

    highlights = json.loads((analysis / "highlight_proposals.json").read_text())
    assert highlights["candidates"], "fixture must yield at least one candidate"
    for candidate in highlights["candidates"]:
        assert candidate["approval_state"] == "proposal"


def test_render_refuses_unapproved_plan(media: Path, tmp_path: Path):
    plan = {"version": 1, "source": str(media),
            "clips": [{"clip_id": "c1", "start": 0.0, "end": 4.0, "approval_state": "proposal"}]}
    path = tmp_path / "clip_plan.proposal.json"
    path.write_text(json.dumps(plan))
    done = cli("render", path, "--out", tmp_path / "clips")
    assert done.returncode == 2, "unapproved plans must exit 2 and render nothing"
    assert not list((tmp_path / "clips").glob("*.mp4")) if (tmp_path / "clips").is_dir() else True


def test_full_chain_render_and_package(media: Path, tmp_path: Path):
    out = tmp_path / "clips"
    plan = {"version": 1, "source": str(media), "approved_by": "declan", "approved_at": "2026-12-08T00:00:00+09:00",
            "clips": [{"clip_id": "short-01", "start": 4.0, "end": 6.0, "approval_state": "approved"},
                      {"clip_id": "short-02", "start": 8.0, "end": 11.0, "approval_state": "approved"}]}
    path = tmp_path / "clip_plan.approved.json"
    path.write_text(json.dumps(plan))

    done = cli("render", path, "--out", out, "--allow-upscale")
    assert done.returncode == 0, done.stderr
    receipt = json.loads((out / "render-receipt.json").read_text())
    assert len(receipt["clips"]) == 2
    for clip in receipt["clips"]:
        rendered = out / clip["path"]
        assert rendered.is_file() and rendered.stat().st_size > 1000
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json",
                                str(rendered)], capture_output=True, text=True)
        duration = float(json.loads(probe.stdout)["format"]["duration"])
        assert abs(duration - clip["duration_s"]) < 0.6, f"rendered duration drifted: {duration} vs {clip['duration_s']}"

    done = cli("package", "--out", out)
    assert done.returncode == 0, done.stderr
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["approved_by"] == "declan"
    assert len(manifest["receipt_sha256"]) == 64
