"""DES-87 cross-stage QA remediation tests (Pre, Pro->Post, Stage Bridge, Direct-Edit)."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts", ROOT / "video-preproduction-skills/scripts", ROOT / "video-production-skills"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)

import apply_previs_plan  # noqa: E402
import project_pro_to_post as p2p  # noqa: E402
import stage_bridge  # noqa: E402


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_stage_bridge_caption_only_uses_real_subcommands():
    spec = stage_bridge._stage_spec("P7", "DEMO", False)  # noqa: SLF001
    assert isinstance(spec, dict)
    routed = stage_bridge.build_spec(direct_route="R-CAPTION-ONLY") if hasattr(stage_bridge, "build_spec") else None
    if routed is None:
        text = (ROOT / "scripts/stage_bridge.py").read_text(encoding="utf-8")
        assert "postproduction.py caption --help" not in text
        assert "postproduction.py caption-plan --help" in text
        assert "postproduction.py caption-render --help" in text


def test_previs_v2v_measure_fix_and_rows_propagation():
    from previs_v2v import pipeline

    assert "measure_fix" in pipeline.FALLBACK_STAGES
    assert "measure_fix" in pipeline._RUNNERS  # noqa: SLF001
    assert "rows=rows" in (ROOT / "video-preproduction-skills/scripts/previs_v2v/pipeline.py").read_text(encoding="utf-8")


def test_apply_previs_plan_refuses_missing_written_plan(tmp_path: Path):
    board = tmp_path / "04_board"
    board.mkdir()
    (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}), encoding="utf-8")
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "t_start", "t_end", "render_mode", "previs_ref"])
        w.writeheader()
        w.writerow({"cut": "S01-C01", "t_start": "0", "t_end": "3", "render_mode": "i2v", "previs_ref": ""})
    res = apply_previs_plan.apply(tmp_path, write=True, require_written=True)
    assert res["applied"] is False and "missing" in res.get("error", "")


def test_project_pro_to_post_blocks_write_on_ungranted_wave2_and_sha_mismatch(tmp_path: Path):
    stems_dir = tmp_path / "07_takes/audio_stems"
    stems_dir.mkdir(parents=True)
    wav = stems_dir / "mx1.wav"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=0.5:r=48000",
        "-ac", "2", "-c:a", "pcm_s24le", str(wav),
    ], check=True)
    (tmp_path / "production-ledger.json").write_text(
        json.dumps({"production": {"batch": {"id": "B1", "revision": 1, "scope_revision": "s1", "clips": []}}}),
        encoding="utf-8",
    )
    (stems_dir / "generated-audio-stems-v1.json").write_text(json.dumps({
        "stems": {"MX-1": {"stem_id": "MX-1", "role": "MX", "path": "07_takes/audio_stems/mx1.wav", "sha256": _sha(wav)}}
    }), encoding="utf-8")

    # Without allow_draft, ungranted_wave2_stems must NOT leave post-intake-request-v1.json on disk
    _, res = p2p.project_pro_to_post(tmp_path, allow_draft=False)
    assert res["ready"] is False
    assert "ungranted_wave2_stems" in res["missing"]
    assert not (tmp_path / "post-intake-request-v1.json").exists()

    # Tampered SHA-256 must be reported in missing
    wav.write_bytes(b"tampered")
    _, res_bad = p2p.project_pro_to_post(tmp_path, allow_draft=False)
    assert any(m.startswith("wave2_stem_sha_mismatch:") for m in res_bad["missing"])


def test_project_pre_to_pro_execution_stage_is_production():
    txt = (ROOT / "scripts/project_pre_to_pro.py").read_text(encoding="utf-8")
    assert '"execution_stage": "production"' in txt
    assert '"mix_stage": "postproduction"' in txt


def test_direct_edit_dub_localize_rejects_silent_output(tmp_path: Path):
    import dub_localize

    vid = tmp_path / "silent.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=160x120:r=10:d=1",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-shortest", "-c:v", "libx264", "-c:a", "aac", str(vid),
    ], check=True)
    wav_dir = tmp_path / "w"
    wav_dir.mkdir()
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-t", "1", "-c:a", "pcm_s24le", str(wav_dir / "u1.wav"),
    ], check=True)
    align = tmp_path / "al.json"
    align.write_text(json.dumps({
        "placements": [{"unit_id": "u1", "status": "measured", "wav": "u1.wav", "placement": {"start_s": 0.0, "approved": True}}]
    }), encoding="utf-8")
    out = tmp_path / "out.mp4"
    with pytest.raises(SystemExit, match="silent audio"):
        dub_localize.mix_voiceover(vid, wav_dir, align, out, require_approved=True)
    assert not out.exists()


def test_direct_edit_longform_to_shorts_smart_reframe_and_non_silent(tmp_path: Path):
    import longform_to_shorts as lfs

    src = tmp_path / "land.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=s=320x180:r=12:d=2",
        "-f", "lavfi", "-i", "sine=f=440:d=2:r=48000",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src),
    ], check=True)
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({
        "version": 1, "source": str(src), "approved_by": "declan", "approved_at": "2026-12-21T00:00:00+09:00",
        "clips": [{"clip_id": "s1", "start": 0.0, "end": 1.5, "approval_state": "approved"}],
    }), encoding="utf-8")
    receipt = lfs.render(plan, tmp_path / "out", allow_upscale=True, smart_reframe=True)
    assert receipt["clips"][0]["non_silent_ok"] is True
    assert (tmp_path / "out/s1.mp4").is_file()
