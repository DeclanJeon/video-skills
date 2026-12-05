"""QA findings D1-D6: graceful failures instead of crashes, and an unforgeable PASS evidence guard (PV07)."""
import csv
import json
from pathlib import Path

import pytest

from previs_v2v import manifest as mf
from previs_v2v import pipeline

CUT = "C1"


def _project(tmp_path, *, header=True, index=True):
    board = tmp_path / "04_board"
    (board / "previs" / "specs").mkdir(parents=True)
    if header:
        (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}))
    if index:
        with (board / "index.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["cut", "render_mode", "previs_ref"])
            w.writeheader()
            w.writerow({"cut": CUT, "render_mode": "previs_v2v", "previs_ref": "CAM-01@v1"})
    return tmp_path


def _run(project, stage="plate", run=lambda c: (0, "", ""), **kw):
    kw.setdefault("legacy_no_refs", True)   # predates the motion bundle (DES-39)
    return pipeline.run_cut(project, CUT, stage=stage, runners=pipeline.Runners(run=run), **kw)


def test_d1_missing_index_csv_is_fail_not_crash(tmp_path):
    r = _run(_project(tmp_path, index=False))
    assert r["status"] == "FAIL" and "index.csv" in r["message"]


def test_d1_missing_or_corrupt_header_is_fail(tmp_path):
    r = _run(_project(tmp_path, header=False))
    assert r["status"] == "FAIL" and "index-header.json" in r["message"]
    p = _project(tmp_path / "x")
    (p / "04_board/index-header.json").write_text("{not json")
    r = _run(p)
    assert r["status"] == "FAIL" and "index-header.json" in r["message"]


def test_d2_unknown_stage_is_fail(tmp_path):
    r = _run(_project(tmp_path), stage="bogus")
    assert r["status"] == "FAIL" and "bogus" in r["message"]


def _ready_for_v2v(tmp_path):
    p = _project(tmp_path)
    cd = p / "04_board/previs" / CUT
    cd.mkdir(parents=True)
    (cd / f"plate_{CUT}.mp4").write_bytes(b"p")
    (cd / "plate_meta.json").write_text(json.dumps({"frames": 120, "fps": 24}))
    (cd / "v2v_prompt.txt").write_text("keep camera")
    return p


def test_d3_missing_tool_is_blocked_not_crash(tmp_path):
    def run(cmd):
        raise FileNotFoundError(cmd[0])
    r = _run(_ready_for_v2v(tmp_path), stage="v2v", run=run)
    assert (r["status"], r["blocked"]) == ("BLOCKED", "missing_tool") and "gflow" in r["message"]


def test_d4_ffprobe_failure_in_plate_stage_is_fail(tmp_path):
    p = _project(tmp_path)
    (p / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(
        {"fps": 24, "resolution": [1280, 720], "shots": [{"id": CUT, "duration_frames": 120}]}))
    cd = p / "04_board/previs" / CUT
    cd.mkdir(parents=True)
    plate = cd / f"plate_{CUT}.mp4"
    plate.write_bytes(b"not a video")  # resume path -> ffprobe is called
    (cd / "plate_meta.json").write_text(json.dumps({"plate_sha256": mf.sha256_file(plate)}))
    r = _run(p, run=lambda c: (1, "", "invalid data") if c[0] == "ffprobe" else (0, "", ""))
    assert r["status"] == "FAIL" and "ffprobe" in r["message"]


BAD_EVIDENCE = ["/etc/hostname", "../outside.png", "notes.txt", "sub/../../outside.png", ""]


@pytest.mark.parametrize("evidence", BAD_EVIDENCE)
def test_d5_manifest_rejects_forged_pass_evidence(tmp_path, evidence):
    base = tmp_path / "cut"
    base.mkdir()
    (base / "x.png").write_bytes(b"png")
    (tmp_path / "outside.png").write_bytes(b"png")
    (base / "notes.txt").write_text("looks fine")
    sha = mf.sha256_file(base / "x.png")
    m = {"schema": mf.SCHEMA, "cut": "C1", "previs_ref": "CAM-01@v1", "spec_sha256": "a",
         "plate": {"path": "x.png", "sha256": sha, "w": 1, "h": 1, "fps": 24, "frames": 1},
         "v2v": {"model": "m", "output": {"path": "x.png", "sha256": sha}},
         "camera_qa": {"auto": "auto_pass", "verdict": "PASS", "visual_evidence": evidence}, "audio_stripped": True}
    assert "PVM03" in {f["code"] for f in mf.validate_manifest(m, base=base)}
    m["camera_qa"]["visual_evidence"] = "x.png"
    assert "PVM03" not in {f["code"] for f in mf.validate_manifest(m, base=base)}


def test_d5_empty_image_is_not_evidence(tmp_path):
    (tmp_path / "e.png").write_bytes(b"")
    assert not mf.evidence_ok(tmp_path, "e.png")


@pytest.fixture
def stub_camera(monkeypatch):
    pytest.importorskip("cv2")
    from previs_v2v import camera_match
    monkeypatch.setattr(camera_match, "compare", lambda *a, **k: {"inlier_mean": {"plate": 0.9, "v2v": 0.9}})
    monkeypatch.setattr(camera_match, "judge", lambda *a, **k: "auto_pass")
    monkeypatch.setattr(camera_match, "side_by_side", lambda p, v, out, **k: (Path(out).write_bytes(b"png"), Path(out))[1])


@pytest.mark.parametrize("evidence", ["/etc/hostname", "../outside.png", "notes.txt"])
def test_d5_qa_stage_never_passes_on_forged_evidence(tmp_path, stub_camera, evidence):
    p = _ready_for_v2v(tmp_path)
    cd = p / "04_board/previs" / CUT
    (cd / f"v2v_{CUT}.mp4").write_bytes(b"v")
    (p / "04_board/previs/outside.png").write_bytes(b"png")
    (cd / "notes.txt").write_text("fine")
    r = _run(p, stage="qa", visual_verdict="PASS", visual_evidence=evidence)
    assert r["status"] == "REVIEW"


def test_d6_qa_with_unreadable_video_is_fail_not_crash(tmp_path):
    pytest.importorskip("cv2")
    p = _ready_for_v2v(tmp_path)
    cd = p / "04_board/previs" / CUT
    (cd / f"v2v_{CUT}.mp4").write_bytes(b"<html>error page</html>")
    r = _run(p, stage="qa")
    assert r["status"] == "FAIL"


def test_pv03_foreign_plate_without_provenance_is_rejected(tmp_path):
    """A video dropped in as plate_<shot>.mp4 (e.g. external footage) must not be accepted on resume."""
    p = _project(tmp_path)
    (p / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(
        {"fps": 24, "resolution": [1280, 720], "shots": [{"id": CUT, "duration_frames": 120}]}))
    cd = p / "04_board/previs" / CUT
    cd.mkdir(parents=True)
    (cd / f"plate_{CUT}.mp4").write_bytes(b"external footage")
    r = _run(p)
    assert r["status"] == "FAIL" and "PV03" in r["message"]


def test_pv03_tampered_plate_is_rejected(tmp_path):
    p = _project(tmp_path)
    (p / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(
        {"fps": 24, "resolution": [1280, 720], "shots": [{"id": CUT, "duration_frames": 120}]}))
    cd = p / "04_board/previs" / CUT
    cd.mkdir(parents=True)
    plate = cd / f"plate_{CUT}.mp4"
    plate.write_bytes(b"rendered by pipeline")
    (cd / "plate_meta.json").write_text(json.dumps({"plate_sha256": mf.sha256_file(plate)}))
    plate.write_bytes(b"swapped afterwards")
    r = _run(p)
    assert r["status"] == "FAIL" and "PV03" in r["message"]


def test_pv03_rendered_plate_failing_validation_keeps_provenance(tmp_path, monkeypatch):
    """Render succeeds but the plate fails validation: a rerun must report the validation failure, not PV03."""
    p = _project(tmp_path)
    (p / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(
        {"fps": 24, "resolution": [1280, 720], "shots": [{"id": CUT, "duration_frames": 120}]}))
    adapter = tmp_path / "a.py"
    adapter.write_text("#")
    probe = json.dumps({"streams": [{"codec_type": "video", "width": 1280, "height": 720, "r_frame_rate": "30/1", "nb_frames": "120"}]})

    def run(cmd):
        if cmd[0] == "ffprobe":
            return 0, probe, ""
        if cmd[0] == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"rendered")
        return 0, "", ""

    first = _run(p, run=run)
    assert first["status"] == "FAIL" and {f["code"] for f in first["findings"]} == {"PLT01"}
    second = _run(p, run=run)
    assert second["status"] == "FAIL" and "PV03" not in second["message"] and second["findings"]


# ---- hardening: id sanitization and per-cut run lock -------------------------------------------

@pytest.mark.parametrize("bad", ["../evil", "a/b", "..", "", "x y", "-lead"])
def test_unsafe_cut_or_shot_id_is_rejected(tmp_path, bad):
    p = _project(tmp_path)
    r = pipeline.run_cut(p, bad, stage="plate", runners=pipeline.Runners(run=lambda c: (0, "", "")))
    assert r["status"] == "FAIL" and "invalid" in r["message"]
    r = pipeline.run_cut(p, CUT, stage="plate", runners=pipeline.Runners(run=lambda c: (0, "", "")), shot_id=bad or "/")
    assert r["status"] == "FAIL" and "invalid" in r["message"]


def test_unsafe_previs_ref_in_index_is_rejected(tmp_path):
    p = _project(tmp_path)
    with (p / "04_board/index.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "render_mode", "previs_ref"])
        w.writeheader()
        w.writerow({"cut": CUT, "render_mode": "previs_v2v", "previs_ref": "../../etc/passwd"})
    r = _run(p)
    assert r["status"] == "FAIL" and "previs_ref" in r["message"]


def test_concurrent_run_on_same_cut_is_blocked_by_lock(tmp_path):
    p = _project(tmp_path)
    cd = p / "04_board/previs" / CUT
    cd.mkdir(parents=True)
    with pipeline.cut_lock(cd):
        r = _run(p)
        assert (r["status"], r["blocked"]) == ("BLOCKED", "lock")
    r2 = _run(p)  # lock released: the run proceeds (and fails later for the missing spec, not for the lock)
    assert r2["blocked"] is None
