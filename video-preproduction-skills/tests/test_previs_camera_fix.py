"""DES-39 §9.4: add the missing camera push-in in post, measured from the generated clip."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from previs_v2v import camera_fix


def test_required_scale_is_the_ratio_of_the_unsatisfied_growth():
    # clip grew 9%, the spec asks 30%: (1.30)/(1.09)
    assert round(camera_fix.required_scale(target_growth=0.30, measured_growth=0.09), 4) == 1.1927
    # already at or over target: no scaling at all (a zoom-out would reveal the frame edge)
    assert camera_fix.required_scale(target_growth=0.30, measured_growth=0.30) == 1.0
    assert camera_fix.required_scale(target_growth=0.30, measured_growth=0.55) == 1.0
    assert camera_fix.required_scale(target_growth=0.30, measured_growth=-0.05) == pytest.approx(1.3684, abs=1e-4)


def test_plan_records_target_measured_and_clamped_scale():
    plan = camera_fix.plan_fix(target_growth=0.30, measured_growth=0.02, max_scale=1.6)
    assert plan["scale"] == pytest.approx(1.2745, abs=1e-4) and plan["clamped"] is False
    assert plan["camera_instability"] == "growth_shortfall"
    clamped = camera_fix.plan_fix(target_growth=0.30, measured_growth=-0.40, max_scale=1.6)
    assert clamped["scale"] == 1.6 and clamped["clamped"] is True and clamped["needed"] > 1.6
    none = camera_fix.plan_fix(target_growth=0.30, measured_growth=0.30)
    assert none["scale"] == 1.0 and none["needed"] == 1.0


def test_low_confidence_measurement_is_not_used():
    plan = camera_fix.plan_fix(target_growth=0.30, measured_growth=0.05, confidence="low")
    assert plan["scale"] == 1.0 and plan["skipped"] == "low_confidence"


def test_filter_zooms_progressively_from_1_to_the_plan_scale():
    f = camera_fix.build_filter(scale=1.2, frames=120, width=1280, height=720, fps=24)
    assert "zoompan" in f and "z=" in f and "1.2" in f
    assert "on/119" in f or "on/(120-1)" in f                     # last frame reaches the full scale
    assert "s=1280x720" in f and "fps=24" in f
    assert f.count("scale=") >= 2                                  # oversample first, back to size after


def test_command_is_argument_list_without_shell_and_drops_audio():
    cmd = camera_fix.build_command(Path("in.mp4"), Path("out.mp4"), scale=1.15, frames=48, width=1280, height=720, fps=24)
    assert cmd[0] == "ffmpeg" and "-vf" in cmd and "-an" in cmd
    assert cmd[cmd.index("-i") + 1] == "in.mp4" and cmd[-1] == "out.mp4"
    assert isinstance(cmd, list) and all(isinstance(x, str) for x in cmd)


def test_identity_plan_produces_no_command():
    plan = camera_fix.plan_fix(target_growth=0.30, measured_growth=0.31)
    assert camera_fix.build_command(Path("in.mp4"), Path("out.mp4"), scale=plan["scale"], frames=10, width=8, height=8, fps=24) is None


# ---- stage in the pipeline -------------------------------------------------
CUT = "S01-C01"


class Fake:
    def __init__(self):
        self.calls = []

    def run(self, cmd):
        self.calls.append(list(cmd))
        if cmd[0] == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"fixed")
        if cmd[0] == "ffprobe":
            return 0, json.dumps({"streams": [{"codec_type": "video", "width": 1280, "height": 720, "r_frame_rate": "24/1", "nb_frames": "120"}]}), ""
        return 0, "", ""


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    monkeypatch.setenv("CP2_CREDIT_GATE", "off")
    from previs_v2v import pipeline

    board = tmp_path / "04_board"
    (board / "previs" / "specs").mkdir(parents=True)
    (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}), encoding="utf-8")
    (board / "index.csv").write_text(f"cut,render_mode,previs_ref\n{CUT},previs_v2v,CAM-01@v1\n", encoding="utf-8")
    spec = {"fps": 24, "resolution": [1280, 720], "shots": [{"id": CUT, "duration_frames": 120, "camera": {"lens_mm": 35, "keyframes": [
        {"frame": 0, "position": [0, -6, 1.5], "target": [0, 0, 1.0]}, {"frame": 119, "position": [0, -4.6, 1.5], "target": [0, 0, 1.0]}]}}]}
    (board / "previs" / "specs" / "CAM-01@v1.json").write_text(json.dumps(spec), encoding="utf-8")
    cd = board / "previs" / CUT
    cd.mkdir()
    (cd / f"plate_{CUT}.mp4").write_bytes(b"plate")
    (cd / f"v2v_{CUT}.mp4").write_bytes(b"v2v")
    (cd / "plate_meta.json").write_text(json.dumps({"plate_sha256": "x" * 64, "frames": 120, "fps": 24}), encoding="utf-8")
    (cd / "v2v_result.json").write_text(json.dumps({
        "tool": "gflow video edit", "gflow_version": "0.114.0", "model": "omni-1.2-flash", "resolution": "720p",
        "aspect": "16:9", "prompt_sha256": "p" * 64, "refs": [], "bundle": "legacy_no_refs", "max_credits": None,
        "credits_before": 1, "credits_after": 0, "attempts": 1, "status": "ok"}), encoding="utf-8")
    return tmp_path, pipeline


def test_measure_uses_the_scale_channel_of_both_clips(project, monkeypatch):
    root, pipeline = project
    from previs_v2v import camera_match
    seen = {}
    monkeypatch.setattr(camera_match, "camera_trajectory",
                        lambda p, **k: {"logscale": [0.0, 0.05] if "plate" in str(p) else [0.0, 0.02], "inlier_mean": 0.85})
    m = camera_fix.measure(root / "04_board/previs" / CUT)
    assert m["plate_growth"] == pytest.approx(0.0513, abs=1e-3)          # exp(0.05)-1
    assert m["clip_growth"] == pytest.approx(0.0202, abs=1e-3)
    assert m["confidence"] == "ok"


def test_measure_reports_low_confidence_for_unreliable_tracking(project, monkeypatch):
    root, _ = project
    from previs_v2v import camera_match
    monkeypatch.setattr(camera_match, "camera_trajectory", lambda p, **k: {"logscale": [0.0, 0.0], "inlier_mean": 0.2})
    assert camera_fix.measure(root / "04_board/previs" / CUT)["confidence"] == "low"
    monkeypatch.setattr(camera_match, "camera_trajectory", lambda p, **k: {"logscale": [0.0, -0.01], "inlier_mean": 0.9})
    assert camera_fix.measure(root / "04_board/previs" / CUT)["confidence"] == "low"   # a pull-back is not a camera state we can post-fix


def test_fix_stage_writes_the_plan_and_the_clip(project, monkeypatch):
    root, pipeline = project
    from previs_v2v import camera_match
    monkeypatch.setattr(camera_match, "camera_trajectory",
                        lambda p, **k: {"logscale": [0.0, 0.2624] if "plate" in str(p) else [0.0, 0.0862], "inlier_mean": 0.85})
    fake = Fake()
    r = pipeline.run_cut(root, CUT, stage="fix", runners=pipeline.Runners(run=fake.run), legacy_no_refs=True)
    assert r["status"] == "ok", r
    cd = root / "04_board/previs" / CUT
    plan = json.loads((cd / "camera_fix.json").read_text(encoding="utf-8"))
    assert plan["target_growth"] == pytest.approx(0.30, abs=0.01) and plan["measured_growth"] == pytest.approx(0.09, abs=0.01)
    assert plan["scale"] > 1.1 and plan["source"].endswith(f"v2v_{CUT}.mp4")
    assert (cd / f"v2v_{CUT}.fixed.mp4").exists()
    cmd = [c for c in fake.calls if c[0] == "ffmpeg"][0]
    assert "-an" in cmd and any("zoompan" in x for x in cmd)


def test_fix_stage_needs_the_clip_and_the_plate(project, monkeypatch):
    root, pipeline = project
    (root / "04_board/previs" / CUT / f"v2v_{CUT}.mp4").unlink()
    r = pipeline.run_cut(root, CUT, stage="fix", runners=pipeline.Runners(run=Fake().run), legacy_no_refs=True)
    assert r["status"] == "FAIL" and "plate or v2v" in r["message"]


def test_handoff_prefers_the_fixed_clip_and_records_it(project, monkeypatch):
    root, pipeline = project
    cd = root / "04_board/previs" / CUT
    (cd / f"v2v_{CUT}.fixed.mp4").write_bytes(b"fixed")
    (cd / "camera_fix.json").write_text(json.dumps({"scale": 1.19, "target_growth": 0.3, "measured_growth": 0.09}), encoding="utf-8")
    (cd / "camera_qa.json").write_text(json.dumps({"verdict": "PASS", "auto": "auto_na"}), encoding="utf-8")
    recorded = {}
    monkeypatch.setattr(pipeline.mf, "build_manifest", lambda **kw: (recorded.update(kw), {"cut": CUT})[1])
    monkeypatch.setattr(pipeline.mf, "validate_manifest", lambda m, base: [])
    seen = {}
    monkeypatch.setattr(pipeline, "strip_audio", lambda src, dst, runner: (seen.update(src=str(src)), Path(dst).write_bytes(b"x"), Path(dst))[2])
    r = pipeline.run_cut(root, CUT, stage="handoff", runners=pipeline.Runners(run=Fake().run), legacy_no_refs=True)
    assert r["status"] == "ok", r
    assert seen["src"].endswith(f"v2v_{CUT}.fixed.mp4")
    assert recorded["v2v"]["post_camera_fix"]["scale"] == 1.19          # the manifest says the clip was post-zoomed


# ---- an explicit measurement beats the unreliable automatic one (real run: ORB scale on these clips gave -19% to +89%)
def test_explicit_measurement_overrides_the_automatic_one():
    plan = camera_fix.plan_fix(target_growth=0.30, measured_growth=0.056, confidence="low", source="user")
    assert plan["scale"] == pytest.approx(1.2311, abs=1e-3) and plan["skipped"] is None
    assert plan["measurement"] == "user"


def test_explicit_measurement_is_refused_when_it_is_negative_or_absent():
    assert camera_fix.plan_fix(target_growth=0.30, measured_growth=-0.2, confidence="low", source="user")["skipped"] == "invalid_measurement"
    assert camera_fix.plan_fix(target_growth=0.30, measured_growth=None, confidence="low")["skipped"] == "no_measurement"


def test_measure_is_ok_on_a_clean_tracking_and_low_otherwise(monkeypatch, tmp_path):
    from previs_v2v import camera_match
    cd = tmp_path / "S01-C01"
    cd.mkdir()
    (cd / "v2v_S01-C01.mp4").write_bytes(b"1")
    (cd / "plate_S01-C01.mp4").write_bytes(b"2")
    tmp_path = cd
    monkeypatch.setattr(camera_match, "camera_trajectory", lambda p, **k: {"logscale": [0.0, 0.05 if "plate" in str(p) else 0.02], "inlier_mean": 0.9})
    assert camera_fix.measure(tmp_path)["confidence"] == "ok"
    monkeypatch.setattr(camera_match, "camera_trajectory",
                        lambda p, **k: {"logscale": [0.0, -0.01] if "v2v" in str(p) else [0.0, 0.0], "inlier_mean": 0.9})
    m = camera_fix.measure(tmp_path)
    assert m["confidence"] == "low" and "does not push in" in m["confidence_reason"]


def test_pipeline_fix_stage_accepts_an_explicit_measurement(project, monkeypatch):
    root, pipeline = project
    from previs_v2v import camera_match
    monkeypatch.setattr(camera_match, "camera_trajectory", lambda p, **k: {"logscale": [0.0, 0.0], "inlier_mean": 0.3})
    fake = Fake()
    r = pipeline.run_cut(root, CUT, stage="fix", runners=pipeline.Runners(run=fake.run), legacy_no_refs=True,
                         measured_growth=0.056)
    assert r["status"] == "ok", r
    plan = json.loads((root / "04_board/previs" / CUT / "camera_fix.json").read_text(encoding="utf-8"))
    assert plan["measurement"] == "user" and plan["scale"] == pytest.approx(1.2322, abs=1e-3)   # 1.3012/1.056
    assert (root / "04_board/previs" / CUT / f"v2v_{CUT}.fixed.mp4").exists()
