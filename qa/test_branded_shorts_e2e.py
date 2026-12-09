"""W11: R-BRANDED-SHORTS-EDIT E2E tests (forensics, 12-axis library, lock, proxy/master render, patch, verify-style, packs)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "scripts/branded_shorts.py")]


def cli(*args: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([*CLI, *[str(a) for a in args]], capture_output=True, text=True, timeout=600)



def approve_creator_pipeline(proj: Path, *, master: bool = False) -> None:
    assert cli("init-pipeline", "--project", proj).returncode == 0
    for stage in (["roughcut", "storyboard"] + (["sound"] if master else [])):
        assert cli("approve-pipeline", "--project", proj, "--stage", stage, "--approved-by", "declan").returncode == 0
    if master:
        assert cli("hardware-report", "--project", proj).returncode == 0


@pytest.fixture(scope="module")
def fixtures(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    base = tmp_path_factory.mktemp("branded_fx")
    src = base / "interview.mp4"
    ref1 = base / "ref1.mp4"
    ref2 = base / "ref2.mp4"
    bright = base / "bright_regression.mp4"

    # Dark studio-like talking-head source clip (16:9, 3s, tone + silence gap)
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=#121418:size=640x360:rate=30:duration=3",
        "-f", "lavfi", "-i", "aevalsrc='sin(440*2*PI*t)*(lt(t,1.0)+gte(t,1.8))':s=16000:d=3",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src),
    ], capture_output=True, check=True)

    # 2 vertical reference clips (9:16, 2s)
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=#16181C:size=270x480:rate=30:duration=2",
        "-f", "lavfi", "-i", "aevalsrc='sin(520*2*PI*t)':s=16000:d=2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(ref1),
    ], capture_output=True, check=True)
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=270x480:rate=30:duration=2",
        "-f", "lavfi", "-i", "aevalsrc='sin(600*2*PI*t)':s=16000:d=2",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(ref2),
    ], capture_output=True, check=True)

    # Bright washed-out 1080x1920 video to trigger style regression failure
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=#F8F8F8:size=1080x1920:rate=30:duration=1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(bright),
    ], capture_output=True, check=True)

    return {"src": src, "ref1": ref1, "ref2": ref2, "bright": bright}


def test_branded_shorts_full_e2e_and_gates(fixtures: dict[str, Path], tmp_path: Path) -> None:
    proj = tmp_path / "proj"

    # 1. analyze-clip refuses without --rights-confirmed
    r_no_rights = cli("analyze-clip", fixtures["src"], "--out", proj)
    assert r_no_rights.returncode == 2

    # 1b. analyze-clip succeeds with --rights-confirmed
    r_an = cli(
        "analyze-clip", fixtures["src"], "--out", proj,
        "--rights-confirmed", "--topic", "wisdom and wealth", "--metaphor", "candle",
    )
    assert r_an.returncode == 0, r_an.stderr
    clip_doc = json.loads((proj / "analysis" / "clip-analysis.json").read_text())
    assert clip_doc["color"]["dark_pixel_ratio"] > 0.8
    assert clip_doc["color"]["dominant_hex"]
    queries = json.loads((proj / "analysis" / "research-queries.json").read_text())
    assert queries["style_prelock_forbidden"] is True
    assert set(queries["axes"]) == {"topic", "metaphor", "color", "format"}

    # 2. prepare-whisperx emits batch Colab T4 job plan
    r_wx = cli("prepare-whisperx", "--out", proj, "--audio", proj / "analysis" / "source.wav", "--language", "en")
    assert r_wx.returncode == 0, r_wx.stderr
    assert (proj / "whisperx_colab" / "colab-job.json").is_file()

    # 3. extract-refs refuses > 5 refs
    r_too_many = cli("extract-refs", *[fixtures["ref1"]] * 6, "--out", proj)
    assert r_too_many.returncode == 2

    # 3b. extract-refs with 2 refs produces 12-axis cards + Guide/Style/*.md + curation-sheet.md (NO HTML whiteboard)
    r_refs = cli("extract-refs", fixtures["ref1"], fixtures["ref2"], "--out", proj)
    assert r_refs.returncode == 0, r_refs.stderr
    idx_doc = json.loads((proj / "library" / "index.json").read_text())
    assert len(idx_doc["cards"]) == 12
    assert all(c["adopted"] is False for c in idx_doc["cards"])
    assert (proj / "Guide" / "Style" / "TM01.md").is_file()
    assert (proj / "curation" / "curation-sheet.md").is_file()
    assert not list(proj.rglob("*.html")), "Claude Whiteboard HTML must not be generated"

    # 4. render refused before human curation lock
    r_pre_lock = cli("render", "--project", proj, "--mode", "proxy")
    assert r_pre_lock.returncode == 2

    # 5. human curation lock
    sel_path = proj / "curation" / "selection.json"
    sel_path.write_text(json.dumps({
        "approved_by": "declan",
        "selected_ids": ["LY01", "TY01", "TM01", "CL01", "FR01", "SD01"],
        "forbidden_ids": ["TR01"],
        "notes": {"TM01": "3프레임 선행"},
        "forbidden_styles": ["washed_white_background", "flat_bright"],
    }), encoding="utf-8")
    r_lock = cli("lock", "--project", proj, "--selection", sel_path)
    assert r_lock.returncode == 0, r_lock.stderr
    assert (proj / "style_lock.json").is_file()
    assert (proj / "requirements.md").is_file()
    lock_doc = json.loads((proj / "style_lock.json").read_text())
    approve_creator_pipeline(proj, master=True)

    # 6. master render refused before 540x960 proxy
    r_no_proxy = cli("render", "--project", proj, "--mode", "master")
    assert r_no_proxy.returncode == 2

    # 7. render 540x960 proxy
    r_proxy = cli("render", "--project", proj, "--mode", "proxy")
    assert r_proxy.returncode == 0, r_proxy.stderr
    proxy_out = json.loads(r_proxy.stdout)
    assert (proxy_out["width"], proxy_out["height"]) == (540, 960)
    assert Path(proxy_out["output_video"]).is_file()

    # 8. patch increments revision while preserving style_lock_sha256
    r_patch = cli("patch", "--project", proj, "--part-id", "TM01", "--start", "0.5", "--end", "1.5", "--note", "강조어 앰버 유지")
    assert r_patch.returncode == 0, r_patch.stderr
    patch_out = json.loads(r_patch.stdout)
    assert patch_out["revision"] == 2
    assert patch_out["style_lock_sha256"] == lock_doc["sha256"]
    assert (proj / "revisions" / "deltas.jsonl").is_file()

    # Re-render proxy for revision 2, then render 1080x1920 master
    assert cli("render", "--project", proj, "--mode", "proxy").returncode == 0
    r_master = cli("render", "--project", proj, "--mode", "master")
    assert r_master.returncode == 0, r_master.stderr
    master_out = json.loads(r_master.stdout)
    assert (master_out["width"], master_out["height"]) == (1080, 1920)

    # 9. verify-style PASS on dark vignette master, FAIL on bright white regression video
    r_vs_ok = cli("verify-style", "--video", master_out["output_video"], "--style-lock", proj / "style_lock.json", "--out", proj, "--expected-mode", "master")
    assert r_vs_ok.returncode == 0, r_vs_ok.stdout + r_vs_ok.stderr

    r_vs_fail = cli("verify-style", "--video", fixtures["bright"], "--style-lock", proj / "style_lock.json", "--out", proj, "--expected-mode", "master")
    assert r_vs_fail.returncode == 1
    rep = json.loads((proj / "qa" / "style-regression-report.json").read_text())
    codes = {r["code"] for r in rep["regressions"]}
    assert "vignette_gradient_lost" in codes or "forbidden_style_bright_regression" in codes

    # 10. export-pack & apply-pack --from-longform (R-LONG-TO-SHORTS handoff)
    packs_dir = tmp_path / "packs"
    r_exp = cli("export-pack", "--project", proj, "--pack-id", "candle-editorial", "--packs-dir", packs_dir)
    assert r_exp.returncode == 0, r_exp.stderr

    lf_dir = tmp_path / "longform_out"
    lf_dir.mkdir()
    lf_clip = lf_dir / "short-01.mp4"
    lf_clip.write_bytes(fixtures["src"].read_bytes())
    lf_manifest = lf_dir / "manifest.json"
    lf_manifest.write_text(json.dumps({
        "version": 1,
        "approved_by": "declan",
        "clips": [{"clip_id": "short-01", "path": "short-01.mp4"}],
    }), encoding="utf-8")

    proj2 = tmp_path / "proj_from_lf"
    r_app = cli(
        "apply-pack", "--project", proj2,
        "--pack", packs_dir / "candle-editorial",
        "--from-longform", lf_manifest, "--clip-id", "short-01",
        "--approved-by", "declan",
    )
    assert r_app.returncode == 0, r_app.stderr
    assert (proj2 / "style_lock.json").is_file()
    assert (proj2 / "edit-spec.json").is_file()


def test_w11_7_real_compositor_and_merge_observations(fixtures: dict[str, Path], tmp_path: Path) -> None:
    import numpy as np
    from PIL import Image

    proj = tmp_path / "proj_full"
    assert cli("analyze-clip", fixtures["src"], "--out", proj, "--rights-confirmed").returncode == 0
    assert cli("extract-refs", fixtures["ref1"], fixtures["ref2"], "--out", proj).returncode == 0

    # 1. merge-observations updates TM01 & BR01 cards + Guide/Style/*.md + curation-sheet.md
    obs_path = tmp_path / "obs.json"
    obs_path.write_text(json.dumps({
        "TM01": {"measured": {"caption_lead_frames": -4, "easing_in": "ease_out_elastic"}},
        "BR01": {"measured": {"broll_share_target": 0.42}},
    }), encoding="utf-8")
    r_mo = cli("merge-observations", "--project", proj, "--observations", obs_path)
    assert r_mo.returncode == 0, r_mo.stderr
    assert set(json.loads(r_mo.stdout)["updated_ids"]) == {"TM01", "BR01"}
    tm_card = json.loads((proj / "library" / "cards" / "TM01.json").read_text())
    assert tm_card["measured"]["caption_lead_frames"] == -4
    assert "ease_out_elastic" in (proj / "Guide" / "Style" / "TM01.md").read_text()

    # 2. lock inherits merged -4 lead frames
    sel = proj / "curation" / "selection.json"
    sel.write_text(json.dumps({
        "approved_by": "declan",
        "selected_ids": ["LY01", "TY01", "TM01", "BR01", "FR01", "SD01"],
        "forbidden_ids": [],
        "forbidden_styles": ["washed_white_background", "flat_bright"],
    }), encoding="utf-8")
    assert cli("lock", "--project", proj, "--selection", sel).returncode == 0
    assert json.loads((proj / "style_lock.json").read_text())["caption_lead_frames"] == -4
    approve_creator_pipeline(proj, master=True)

    # Create synthetic B-roll image (amber) and synthetic BGM WAV
    broll_png = proj / "broll_amber.png"
    Image.new("RGB", (400, 400), (220, 140, 30)).save(broll_png, "PNG")
    bgm_wav = proj / "bgm.wav"
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "aevalsrc='sin(220*2*PI*t)':s=16000:d=3",
        str(bgm_wav),
    ], capture_output=True, check=True)

    # 3. Unapproved BGM must be refused (exit 2)
    spec_path = proj / "edit-spec.json"
    spec = json.loads(spec_path.read_text())
    spec["segments"] = [{"start": 0.2, "end": 1.0}, {"start": 1.8, "end": 2.6}]  # 1.6s total
    spec["broll_overlays"] = [{"path": "broll_amber.png", "start": 0.2, "end": 1.0, "mode": "inset"}]
    spec["captions"] = [{"start": 0.50, "end": 1.30, "lines": ["핵심 문장 테스트"]}]
    spec["bgm"] = {"path": "bgm.wav", "approved": False}
    spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    assert cli("render", "--project", proj, "--mode", "proxy").returncode == 2

    # 4. Approve BGM + patch TM01 live overrides (-5f lead, accent_words=["핵심"])
    spec["bgm"] = {"path": "bgm.wav", "approved": True, "volume_db": -16.0, "ducking": True}
    spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    r_patch = cli(
        "patch", "--project", proj, "--part-id", "TM01",
        "--start", "0.1", "--end", "1.2", "--note", "선행 -5f 및 강조어 적용",
        "--params-json", json.dumps({"lead_frames": -5, "accent_words": ["핵심"]}),
    )
    assert r_patch.returncode == 0, r_patch.stderr

    # 5. Render proxy & verify: duration ~1.6s, live override -5f in receipt+ASS, B-roll pixels composited
    r_proxy = cli("render", "--project", proj, "--mode", "proxy")
    assert r_proxy.returncode == 0, r_proxy.stderr
    proxy_out = json.loads(r_proxy.stdout)
    assert 1.3 <= proxy_out["duration_s"] <= 1.9
    assert proxy_out["applied_overrides"]["caption_lead_frames"] == -5
    ass_txt = (proj / "renders" / "captions_proxy.ass").read_text(encoding="utf-8")
    # 0.50s + (-5/30 = -0.1667s) = 0.33s
    assert "Dialogue: 0,0:00:00.33," in ass_txt
    assert "&H0053C4F6" in ass_txt  # #F6C453 accent color applied to "핵심"

    # Extract frame at 0.5s (B-roll active) vs 1.3s (B-roll inactive) and confirm pixel difference
    f_br = tmp_path / "f_br.png"
    f_no = tmp_path / "f_no.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "0.5", "-i", proxy_out["output_video"], "-frames:v", "1", str(f_br)], check=True, capture_output=True)
    subprocess.run(["ffmpeg", "-y", "-ss", "1.3", "-i", proxy_out["output_video"], "-frames:v", "1", str(f_no)], check=True, capture_output=True)
    mean_diff = float(np.abs(np.array(Image.open(f_br), dtype=np.float32) - np.array(Image.open(f_no), dtype=np.float32)).mean())
    assert mean_diff > 5.0, f"B-roll overlay did not change pixels as expected (mean_diff={mean_diff})"

    # 6. Render master (1080x1920 with B-roll + BGM ducking + loudnorm) and verify-style PASS
    r_master = cli("render", "--project", proj, "--mode", "master")
    assert r_master.returncode == 0, r_master.stderr
    master_out = json.loads(r_master.stdout)
    assert (master_out["width"], master_out["height"]) == (1080, 1920)
    r_vs = cli("verify-style", "--video", master_out["output_video"], "--style-lock", proj / "style_lock.json", "--out", proj, "--expected-mode", "master")
    assert r_vs.returncode == 0, r_vs.stdout + r_vs.stderr


def test_creator_pipeline_scaffold_approval_and_render_gates(fixtures: dict[str, Path], tmp_path: Path) -> None:
    """W13: creator-editing playbook gates — roughcut/storyboard/sound approval + hardware report."""
    proj = tmp_path / "proj_pipeline"
    assert cli("analyze-clip", fixtures["src"], "--out", proj, "--rights-confirmed").returncode == 0
    assert cli("extract-refs", fixtures["ref1"], fixtures["ref2"], "--out", proj).returncode == 0
    sel = proj / "curation" / "selection.json"
    sel.write_text(json.dumps({
        "approved_by": "declan",
        "selected_ids": ["LY01", "TY01", "TM01", "CL01", "FR01", "SD01"],
        "forbidden_ids": [],
        "forbidden_styles": ["washed_white_background", "flat_bright"],
    }), encoding="utf-8")
    assert cli("lock", "--project", proj, "--selection", sel).returncode == 0

    r_init = cli("init-pipeline", "--project", proj)
    assert r_init.returncode == 0, r_init.stderr
    assert (proj / "pipeline" / "roughcut-plan.json").is_file()
    assert (proj / "pipeline" / "storyboard-plan.json").is_file()
    assert (proj / "pipeline" / "sound-curation.json").is_file()
    assert (proj / "pipeline" / "roughcut-waveform.png").is_file()

    # Proxy render is refused until the cheap creative decisions are approved.
    assert cli("render", "--project", proj, "--mode", "proxy").returncode == 2

    assert cli("approve-pipeline", "--project", proj, "--stage", "roughcut", "--approved-by", "declan").returncode == 0
    assert cli("approve-pipeline", "--project", proj, "--stage", "storyboard", "--approved-by", "declan").returncode == 0
    assert cli("check-pipeline", "--project", proj, "--mode", "proxy").returncode == 0

    # Master additionally requires sound curation approval and a hardware report.
    assert cli("render", "--project", proj, "--mode", "proxy").returncode == 0
    assert cli("check-pipeline", "--project", proj, "--mode", "master").returncode == 2
    assert cli("approve-pipeline", "--project", proj, "--stage", "sound", "--approved-by", "declan").returncode == 0
    assert cli("hardware-report", "--project", proj).returncode == 0
    assert cli("check-pipeline", "--project", proj, "--mode", "master").returncode == 0
