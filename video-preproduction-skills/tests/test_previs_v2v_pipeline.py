"""DES-35 §5 PV0-PV5 pipeline with fake runners (no Blender/gflow/ffmpeg/credits)."""
import csv
import json
from pathlib import Path

import pytest

from previs_v2v import pipeline
from previs_v2v.manifest import validate_manifest

CUT = "S01-C03"
MODELS = {"video": {"models": [{"name": "omni_1_2_flash", "aliases": ["omni-1.2-flash"], "ref_cap": 7,
                                "max_duration": 15, "retires_on": None}]}}
PROBE = json.dumps({"streams": [{"codec_type": "video", "width": 1280, "height": 720, "r_frame_rate": "24/1",
                                 "nb_frames": "120"}]})
OK = {"status": "ok", "succeeded": True}
WAF = {"status": "fail", "error": {"type": "https://gflow-cli.dev/errors/waf-rejection"}}


class Fake:
    def __init__(self, gflow_payloads=(OK,)):
        self.calls, self.gflow_payloads = [], list(gflow_payloads)
        self.credits = [7000, 6970]

    def run(self, cmd):
        self.calls.append(list(cmd))
        tool = cmd[0]
        if tool == "ffprobe":
            return 0, PROBE, ""
        if tool == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"clip:" + cmd[-1].encode())
            return 0, "", ""
        if "plateforge" in str(tool):
            return 0, "", ""
        if cmd[:3] == ["gflow", "video", "edit"]:
            payload = self.gflow_payloads.pop(0)
            if payload.get("status") == "ok":
                Path(cmd[cmd.index("--out-file") + 1]).write_bytes(b"v2v")
            return 0, json.dumps(payload), ""
        if cmd[:2] == ["gflow", "--version"]:
            return 0, "gflow, version 0.112.0", ""
        if cmd[:2] == ["gflow", "models"]:
            return 0, json.dumps(MODELS), ""
        if cmd[:3] == ["gflow", "credits", "list"]:
            return 0, json.dumps({"total_credits": self.credits.pop(0) if self.credits else 6970}), ""
        raise AssertionError(f"unexpected command {cmd}")


@pytest.fixture
def project(tmp_path, monkeypatch):
    board = tmp_path / "04_board"
    (board / "previs" / "specs").mkdir(parents=True)
    (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}), encoding="utf-8")
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "render_mode", "previs_ref"])
        w.writeheader()
        w.writerow({"cut": CUT, "render_mode": "previs_v2v", "previs_ref": "CAM-03@v2"})
    spec = {"fps": 24, "resolution": [1280, 720], "shots": [{"id": CUT, "duration_frames": 120}]}
    (board / "previs" / "specs" / "CAM-03@v2.json").write_text(json.dumps(spec), encoding="utf-8")
    forge = tmp_path / "plateforge"
    forge.write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setenv("PLATEFORGE_BIN", str(forge))
    (board / "previs" / CUT).mkdir()
    (board / "previs" / CUT / "v2v_prompt.txt").write_text("keep camera exactly", encoding="utf-8")
    return tmp_path


def run(project, stage, fake, *, now=1000.0, sleeps=None, **kw):
    sleeps = [] if sleeps is None else sleeps
    kw.setdefault("legacy_no_refs", True)       # DES-35 behaviour: these tests predate the motion bundle (DES-39)
    return pipeline.run_cut(project, CUT, stage=stage, runners=pipeline.Runners(run=fake.run),
                            now=lambda: now, sleeper=sleeps.append, **kw)


def cut_dir(project):
    return project / "04_board" / "previs" / CUT


def test_stage_plate_creates_plate_and_checks_it(project):
    fake = Fake()
    r = run(project, "plate", fake)
    assert r["status"] == "ok" and (cut_dir(project) / f"plate_{CUT}.mp4").exists()
    assert any(c[0] == "ffprobe" for c in fake.calls)


def test_resume_skips_existing_plate(project):
    fake = Fake()
    run(project, "plate", fake)
    renders = lambda: len([c for c in fake.calls if (c[0] == "blender" or "plateforge" in str(c[0])) and "--output" in c])  # noqa: E731
    assert renders() == 1
    run(project, "plate", fake)
    assert renders() == 1


def test_stage_plate_missing_spec_fails(project):
    (project / "04_board" / "previs" / "specs" / "CAM-03@v2.json").unlink()
    r = run(project, "plate", Fake())
    assert r["status"] == "FAIL" and "CAM-03@v2" in r["message"]


def test_stage_v2v_submits_and_records_credits(project):
    fake = Fake()
    run(project, "plate", fake)
    r = run(project, "v2v", fake)
    assert r["status"] == "ok"
    rec = json.loads((cut_dir(project) / "v2v_result.json").read_text())
    assert (rec["model"], rec["credits_before"], rec["credits_after"], rec["attempts"]) == ("omni-1.2-flash", 7000, 6970, 1)
    edit = [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]][0]
    assert edit[edit.index("--max-credits") + 1] == "100"


def test_stage_v2v_waits_for_spacing_between_cuts(project):
    fake = Fake((OK, OK))
    run(project, "plate", fake)
    run(project, "v2v", fake, now=1000.0)
    sleeps = []
    run(project, "v2v", fake, now=1100.0, sleeps=sleeps)
    assert sleeps == [500.0]


def test_stage_v2v_waf_returns_blocked_cooldown(project):
    fake = Fake((WAF,))
    run(project, "plate", fake)
    r = run(project, "v2v", fake)
    assert (r["status"], r["blocked"]) == ("BLOCKED", "cooldown")
    assert pipeline.EXIT_CODES["BLOCKED"] == 3


def test_preflight_reports_manual_consent_and_missing_tools():
    none = {"node": False, "deps": False, "chrome": False}
    items = {i["item"]: i for i in pipeline.preflight(which=lambda n: None, find_spec=lambda n: None,
                                                     plateforge=False, threejs=none)}
    assert items["plateforge"]["status"] == items["threejs"]["status"] == "missing"
    assert items["gflow"]["status"] == items["opencv"]["status"] == "missing"
    assert items["blender"]["status"] == "optional"  # DES-82: Blender is optional headless engine, never required
    assert items["flow_upload_consent"]["status"] == "manual"
    ready = {"node": True, "deps": True, "chrome": True}
    ok = {i["item"]: i for i in pipeline.preflight(which=lambda n: "/bin/x", find_spec=lambda n: object(),
                                                  plateforge=True, threejs=ready)}
    assert ok["plateforge"]["status"] == ok["threejs"]["status"] == ok["gflow"]["status"] == "ok"


def _prepare_through_v2v(project, fake):
    run(project, "plate", fake)
    run(project, "v2v", fake)


@pytest.fixture
def stub_camera(monkeypatch):
    pytest.importorskip("cv2")
    from previs_v2v import camera_match

    monkeypatch.setattr(camera_match, "compare", lambda *a, **k: {"inlier_mean": {"plate": 0.9, "v2v": 0.9}})
    monkeypatch.setattr(camera_match, "judge", lambda *a, **k: "auto_pass")
    monkeypatch.setattr(camera_match, "side_by_side",
                        lambda p, v, out, **k: (Path(out).write_bytes(b"png"), Path(out))[1])


def test_stage_qa_never_pass_without_visual_evidence_file(project, stub_camera):
    fake = Fake()
    _prepare_through_v2v(project, fake)
    r = run(project, "qa", fake)
    assert r["status"] == "REVIEW" and (cut_dir(project) / "compare.png").exists()
    r = run(project, "qa", fake, visual_verdict="PASS")  # verdict but no evidence file
    assert r["status"] == "REVIEW"


def test_stage_qa_pass_when_evidence_supplied(project, stub_camera):
    fake = Fake()
    _prepare_through_v2v(project, fake)
    r = run(project, "qa", fake, visual_verdict="PASS", visual_evidence="compare.png")
    assert r["status"] == "ok"
    assert json.loads((cut_dir(project) / "camera_qa.json").read_text())["verdict"] == "PASS"


def test_handoff_strips_audio_and_writes_valid_manifest(project, stub_camera):
    fake = Fake()
    _prepare_through_v2v(project, fake)
    run(project, "qa", fake, visual_verdict="PASS", visual_evidence="compare.png")
    r = run(project, "handoff", fake)
    assert r["status"] == "ok"
    manifest = json.loads((cut_dir(project) / "previs-v2v-manifest.json").read_text())
    assert validate_manifest(manifest, base=cut_dir(project)) == []
    assert manifest["audio_stripped"] is True and manifest["previs_ref"] == "CAM-03@v2"
    strip = [c for c in fake.calls if c[0] == "ffmpeg" and "-an" in c and "copy" in c]
    assert strip


def test_handoff_refuses_when_qa_not_pass(project, stub_camera):
    fake = Fake()
    _prepare_through_v2v(project, fake)
    run(project, "qa", fake)  # REVIEW
    assert run(project, "handoff", fake)["status"] == "FAIL"


def test_shot_id_may_differ_from_cut_id(project):
    spec_path = project / "04_board" / "previs" / "specs" / "CAM-03@v2.json"
    spec = json.loads(spec_path.read_text())
    spec["shots"][0]["id"] = "SH01"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    fake = Fake()
    assert run(project, "plate", fake, shot_id="SH01")["status"] == "ok"
    assert (cut_dir(project) / "plate_SH01.mp4").exists()
    assert pipeline.main(["--project", str(project), "--cut", "NOPE", "--stage", "plate", "--shot-id", "SH01"]) == 1


def test_failed_submission_records_error_summary(project):
    drift = {"status": "fail", "error": {"title": "Flow UI selector drift", "detail": "control did not respond"}}
    fake = Fake((drift, drift))
    run(project, "plate", fake)
    r = run(project, "v2v", fake)
    rec = json.loads((cut_dir(project) / "v2v_result.json").read_text())
    assert r["status"] == "FAIL" and rec["attempts"] == 2
    assert rec["error"]["title"] == "Flow UI selector drift" and "did not respond" in rec["error"]["detail"]
    assert "Flow UI selector drift" in r["message"]


def test_plate_meta_records_emotion_grammar_when_intent(project):
    spec_path = project / "04_board" / "previs" / "specs" / "CAM-03@v2.json"
    spec = json.loads(spec_path.read_text())
    spec["subjects"] = [
        {"id": "CHR-01", "size_m": [0.5, 0.35, 1.7], "position": [0, 0, 0], "color_rgba": [1, 1, 1, 1]}
    ]
    shot = spec["shots"][0]
    shot["subject_ids"] = ["CHR-01"]
    shot["camera"] = {
        "sensor_width_mm": 36, "lens_mm": 65, "clip_start_m": 0.1, "clip_end_m": 100,
        "interpolation": "linear",
        "keyframes": [
            {"frame": 0, "position": [0, -1.2, 2.0], "target": [0, 0, 1.28]},
            {"frame": 119, "position": [0, -1.2, 2.0], "target": [0, 0, 1.28]},
        ],
    }
    shot["intent"] = {"emotion_tag": "공포", "sg_rule": "SG-12", "target_size": "CU", "target_angle": "high"}
    spec_path.write_text(json.dumps(spec))

    r = run(project, "plate", Fake())
    assert r["status"] == "ok"
    meta = json.loads((cut_dir(project) / "plate_meta.json").read_text())
    assert "emotion_grammar" in meta
    assert meta["emotion_grammar"]["verdict"] in {"pass", "fail"}
    assert meta["emotion_grammar"]["intended"]["sg_rule"] == "SG-12"
    # 이 기하는 CU/high 의도와 일치해야 한다
    assert meta["emotion_grammar"]["verdict"] == "pass"


def test_plate_meta_without_intent_has_no_emotion_grammar(project):
    r = run(project, "plate", Fake())
    assert r["status"] == "ok"
    meta = json.loads((cut_dir(project) / "plate_meta.json").read_text())
    assert "emotion_grammar" not in meta


def test_qa_report_surfaces_emotion_grammar(project, stub_camera):
    import json as _json
    cd = cut_dir(project)
    cd.mkdir(parents=True, exist_ok=True)
    (cd / f"plate_S01-C03.mp4").write_bytes(b"plate")
    (cd / f"v2v_{CUT}.mp4").write_bytes(b"v2v")
    (cd / "plate_meta.json").write_text(_json.dumps({
        "emotion_grammar": {"verdict": "pass", "intended": {"sg_rule": "SG-12", "emotion_tag": "공포"}}
    }))
    (cd / "evidence.png").write_bytes(b"img")
    r = run(project, "qa", Fake(), visual_evidence="evidence.png", visual_verdict="PASS")
    assert r["status"] == "ok", r
    qa = _json.loads((cd / "camera_qa.json").read_text())
    assert qa["emotion_grammar"]["intended"]["sg_rule"] == "SG-12"
