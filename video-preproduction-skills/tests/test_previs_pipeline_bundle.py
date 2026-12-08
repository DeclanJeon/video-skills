"""DES-39 §7: bundle stage, v2v consumes the bundle (refs uploaded with the plate), credit gate, hash guard."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

from cp2.ledger import Ledger
from previs_v2v import bundle, gflow_runner, pipeline

CUT = "S01-C03"
MODELS = {"video": {"models": [{"name": "omni_1_2_flash", "aliases": ["omni-1.2-flash"], "ref_cap": 7, "max_duration": 15,
                                "retires_on": None, "durations": [3, 4, 5]}]}}
PROBE = json.dumps({"streams": [{"codec_type": "video", "width": 1280, "height": 720, "r_frame_rate": "24/1", "nb_frames": "120"}]})


class Fake:
    def __init__(self):
        self.calls = []

    def run(self, cmd):
        self.calls.append(list(cmd))
        tool = cmd[0]
        if tool == "ffprobe":
            return 0, PROBE, ""
        if tool == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"clip:" + cmd[-1].encode())
            return 0, "", ""
        if tool == "blender":
            return 0, "Blender 5.2.2 LTS", ""
        if "plateforge" in str(tool):
            return 0, "", ""
        if cmd[:3] == ["gflow", "video", "edit"]:
            Path(cmd[cmd.index("--out-file") + 1]).write_bytes(b"v2v")
            return 0, json.dumps({"status": "ok", "succeeded": True}), ""
        if cmd[:3] == ["gflow", "video", "i2v"]:
            Path(cmd[cmd.index("--out-file") + 1]).write_bytes(b"i2v")
            return 0, json.dumps({"status": "ok", "succeeded": True}), ""
        if cmd[:2] == ["gflow", "--version"]:
            return 0, "gflow, version 0.114.0", ""
        if cmd[:2] == ["gflow", "models"]:
            return 0, json.dumps(MODELS), ""
        if cmd[:3] == ["gflow", "credits", "list"]:
            return 0, json.dumps({"total_credits": 7000}), ""
        raise AssertionError(f"unexpected command {cmd}")


def kf(frame, pos, tgt=(0, 0, 1)):
    return {"frame": frame, "position": list(pos), "target": list(tgt)}


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    root = tmp_path
    board = root / "04_board"
    cd = board / "previs" / CUT
    (board / "previs" / "specs").mkdir(parents=True)
    cd.mkdir(parents=True)
    (board / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}), encoding="utf-8")
    (board / "index.csv").write_text(f"cut,render_mode,previs_ref\n{CUT},previs_v2v,CAM-03@v2\n", encoding="utf-8")
    spec = {"fps": 24, "resolution": [1280, 720], "shots": [{"id": CUT, "duration_frames": 120,
            "camera": {"keyframes": [kf(0, (0, -5, 1.6)), kf(119, (0, -2, 1.6))], "interpolation": "linear", "lens_mm": 35}}]}
    (board / "previs" / "specs" / "CAM-03@v2.json").write_text(json.dumps(spec), encoding="utf-8")
    adapter = root / "build_previs.py"
    adapter.write_text("#", encoding="utf-8")
    monkeypatch.setenv("BLENDER_PREVIS_SCRIPT", str(adapter))
    book = Ledger.load(root)
    elements = []
    for ident, role, design in (("REF-S01-C03-panel", "start_continuity", "LOC-01@v1"), ("REF-CHR-01-front", "identity_ref", "CHR-01@v1")):
        f = root / "05_sheet" / f"{ident}.png"
        f.parent.mkdir(exist_ok=True)
        f.write_bytes(b"\x89PNG" + ident.encode())
        book.register(ident, f.relative_to(root), 1, [])
        elements.append({"element": ident, "design": design, "delivery": "reference", "asset": f"{ident}@v1", "role": role,
                         "imports": ["identity"], "excludes": ["background"]})
    (root / "06_prompt").mkdir()
    (root / "06_prompt" / "VPR-01.refplan.json").write_text(json.dumps({"gen": "GEN-01", "elements": elements}), encoding="utf-8")
    (cd / "bundle-input.json").write_text(json.dumps({
        "cut": CUT, "gen": "GEN-01", "refplan": "06_prompt/VPR-01.refplan.json",
        "subjects": [{"id": "CHR-01", "name": "the shopkeeper", "facing": "to the right", "action": "walks left to right"}],
        "appearance": "worn apron", "risk": [], "accepted_risk": None}), encoding="utf-8")
    return root


def run(project, stage, fake, **kw):
    return pipeline.run_cut(project, CUT, stage=stage, runners=pipeline.Runners(run=fake.run), now=lambda: 1000.0,
                            sleeper=lambda s: None, **kw)


def cd(project):
    return project / "04_board" / "previs" / CUT


def make_bundle(project, fake):
    assert run(project, "plate", fake)["status"] == "ok"
    r = run(project, "bundle", fake)
    assert r["status"] == "ok", r
    return r


def test_bundle_stage_runs_after_plate_and_reports_register_candidates(project):
    r = make_bundle(project, Fake())
    assert (cd(project) / "motion-bundle.json").is_file() and (cd(project) / "v2v_prompt.txt").is_file()
    assert r["register_candidates"][0]["artifact"] == f"REF-{CUT}-plate"
    assert "bundle" in pipeline.STAGES and pipeline.STAGES.index("bundle") == pipeline.STAGES.index("plate") + 1


def test_bundle_stage_fails_with_findings_when_input_is_missing(project):
    fake = Fake()
    run(project, "plate", fake)
    (cd(project) / "bundle-input.json").unlink()
    r = run(project, "bundle", fake)
    assert r["status"] == "FAIL" and any(f["code"] == "BN01" for f in r["findings"])


def test_v2v_uploads_the_plate_with_the_bundle_refs_and_records_them(project):
    fake = Fake()
    make_bundle(project, fake)
    r = run(project, "v2v", fake)
    assert r["status"] == "ok", r
    edit = [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]][0]
    refs = [edit[i + 1] for i, tok in enumerate(edit) if tok == "--ref"]
    assert [Path(x).name for x in refs] == ["REF-S01-C03-panel.png", "REF-CHR-01-front.png"]    # panel first
    assert Path(edit[3]).name == f"plate_{CUT}.mp4"
    prompt = (cd(project) / "v2v_prompt.txt").read_text(encoding="utf-8")
    assert edit[4] == prompt and "Image 2" in prompt
    rec = json.loads((cd(project) / "v2v_result.json").read_text(encoding="utf-8"))
    assert [(x["slot"], x["role"]) for x in rec["refs"]] == [(1, "start_continuity"), (2, "identity_ref")]
    assert all(len(x["sha256"]) == 64 for x in rec["refs"]) and rec["bundle"].endswith("motion-bundle.json")


def test_v2v_without_a_bundle_fails_unless_legacy_is_explicit(project):
    fake = Fake()
    run(project, "plate", fake)
    (cd(project) / "v2v_prompt.txt").write_text("keep camera exactly", encoding="utf-8")
    r = run(project, "v2v", fake)
    assert r["status"] == "FAIL" and "bundle" in r["message"]
    assert not [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]]
    ok = run(project, "v2v", fake, legacy_no_refs=True)
    assert ok["status"] == "ok"
    edit = [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]][0]
    assert "--ref" not in edit
    assert json.loads((cd(project) / "v2v_result.json").read_text(encoding="utf-8"))["bundle"] == "legacy_no_refs"


@pytest.mark.parametrize("what", ["plate", "ref", "prompt"])
def test_v2v_refuses_when_bytes_changed_after_the_bundle(project, what):
    fake = Fake()
    make_bundle(project, fake)
    if what == "plate":
        (cd(project) / f"plate_{CUT}.mp4").write_bytes(b"swapped")
    elif what == "ref":
        (project / "05_sheet/REF-CHR-01-front.png").write_bytes(b"swapped")
    else:
        (cd(project) / "v2v_prompt.txt").write_text("edited", encoding="utf-8")
    r = run(project, "v2v", fake)
    assert r["status"] == "FAIL" and r["findings"]
    assert not [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]]


def test_prompt_override_is_rejected_when_a_bundle_exists(project):
    fake = Fake()
    make_bundle(project, fake)
    r = run(project, "v2v", fake, prompt="my own words")
    assert r["status"] == "FAIL" and "bundle" in r["message"]


# ---- credit approval (DES-36 §8.3) and caps
@pytest.mark.credit_gate
def test_v2v_is_blocked_until_the_user_approved_the_estimate_and_then_has_no_cap(project):
    from cp2 import credit_gate
    fake = Fake()
    make_bundle(project, fake)
    blocked = run(project, "v2v", fake)
    assert blocked["status"] == "BLOCKED" and blocked["blocked"] == "credit_approval"
    assert not [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]]
    credit_gate.write_report(project, credit_gate.build_report(project, credits_per_clip=15))
    credit_gate.approve(project, "예상 15 크레딧 확인, 진행")
    ok = run(project, "v2v", fake)
    assert ok["status"] == "ok"
    edit = [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]][0]
    assert "--no-max-credits" in edit and "--max-credits" not in edit
    assert json.loads((cd(project) / "v2v_result.json").read_text(encoding="utf-8"))["max_credits"] is None


@pytest.mark.credit_gate
def test_explicit_cap_is_still_honoured_after_approval(project):
    from cp2 import credit_gate
    fake = Fake()
    make_bundle(project, fake)
    credit_gate.write_report(project, credit_gate.build_report(project, credits_per_clip=15))
    credit_gate.approve(project, "진행")
    run(project, "v2v", fake, max_credits=40)
    edit = [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]][0]
    assert edit[edit.index("--max-credits") + 1] == "40"


def test_gate_off_keeps_the_legacy_default_cap(project):
    fake = Fake()
    make_bundle(project, fake)
    run(project, "v2v", fake)
    edit = [c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]][0]
    assert edit[edit.index("--max-credits") + 1] == "100"


# ---- previs_i2v fallback builder (DES-39 §10)
def test_i2v_builder_uses_frames_never_refs():
    cmd = gflow_runner.build_i2v_command(Path("panel.png"), "camera dollies in", model="omni-1.2-flash", aspect="16:9",
                                         out_file=Path("o.mp4"), max_credits=None, end_frame=Path("end.png"), duration_s=5)
    assert cmd[:3] == ["gflow", "video", "i2v"] and "--ref" not in cmd
    assert cmd[cmd.index("--initial-frame") + 1] == "panel.png" and cmd[cmd.index("--end-frame") + 1] == "end.png"
    assert cmd[cmd.index("--duration") + 1] == "5" and "--no-max-credits" in cmd


def test_i2v_builder_rejects_end_frame_over_ten_seconds():
    with pytest.raises(ValueError):
        gflow_runner.build_i2v_command(Path("a.png"), "p", model="omni-1.2-flash", aspect="16:9", out_file=Path("o.mp4"),
                                       max_credits=10, end_frame=Path("b.png"), duration_s=12)


def test_i2v_fallback_executes_with_the_panel_and_records_pv09(project):
    fake = Fake()
    make_bundle(project, fake)
    r = run(project, "i2v", fake, fallback_reason="v2v camera QA failed")
    assert r["status"] == "ok", r
    cmd = [c for c in fake.calls if c[:3] == ["gflow", "video", "i2v"]][0]
    assert "--ref" not in cmd
    assert Path(cmd[cmd.index("--initial-frame") + 1]).name == "REF-S01-C03-panel.png"
    assert Path(cmd[cmd.index("--out-file") + 1]).name == f"v2v_{CUT}.mp4"
    rec = json.loads((cd(project) / "v2v_result.json").read_text(encoding="utf-8"))
    assert rec["tool"] == "gflow video i2v"
    assert rec["fallback_from"] == "previs_v2v" and rec["fallback_reason"] == "v2v camera QA failed"
    assert rec["camera_lock"] == "not_fixed"
    prompt = (cd(project) / "i2v_prompt.txt").read_text(encoding="utf-8")
    assert "camera dollies" in prompt and "Image 1" not in prompt and "gray proxy" not in prompt


def test_i2v_fallback_requires_an_explicit_reason(project):
    fake = Fake()
    make_bundle(project, fake)
    r = run(project, "i2v", fake)
    assert r["status"] == "FAIL" and "fallback-reason" in r["message"]


# ---- auto camera metric is not applicable when a subject moves (real run: B REVIEW vs a plate copy auto_pass)
@pytest.fixture
def recorded_judge(monkeypatch):
    pytest.importorskip("cv2")
    from previs_v2v import camera_match
    seen = {}
    monkeypatch.setattr(camera_match, "compare", lambda *a, **k: {"inlier_mean": {"plate": 0.9, "v2v": 0.9}})

    def judge(metrics, *, parallax=False):
        seen["parallax"] = parallax
        return "auto_na" if parallax else "auto_pass"
    monkeypatch.setattr(camera_match, "judge", judge)
    monkeypatch.setattr(camera_match, "side_by_side", lambda p, v, out, **k: (Path(out).write_bytes(b"png"), Path(out))[1])
    return seen


def _ready_for_qa(project):
    fake = Fake()
    run(project, "plate", fake)
    (cd(project) / f"v2v_{CUT}.mp4").write_bytes(b"v2v")


def test_qa_marks_the_auto_metric_not_applicable_for_a_cut_with_a_moving_subject(project, recorded_judge):
    extras = project / "04_board/previs/specs/CAM-03@v2.extras.json"
    extras.write_text(json.dumps({"mannequins": {"CH01": {"facing_deg": 90, "gait": True}}}), encoding="utf-8")
    _ready_for_qa(project)
    r = run(project, "qa", Fake(), legacy_no_refs=True)
    assert recorded_judge["parallax"] is True
    qa = json.loads((cd(project) / "camera_qa.json").read_text(encoding="utf-8"))
    assert qa["auto"] == "auto_na" and qa["auto_na_reason"] == "moving_subject" and r["status"] == "REVIEW"


def test_qa_keeps_the_auto_metric_for_a_camera_only_cut(project, recorded_judge):
    _ready_for_qa(project)
    run(project, "qa", Fake(), legacy_no_refs=True)
    assert recorded_judge["parallax"] is False
    assert json.loads((cd(project) / "camera_qa.json").read_text(encoding="utf-8"))["auto_na_reason"] is None


def test_declared_parallax_is_still_reported_as_the_reason(project, recorded_judge):
    _ready_for_qa(project)
    run(project, "qa", Fake(), legacy_no_refs=True, parallax=True)
    assert json.loads((cd(project) / "camera_qa.json").read_text(encoding="utf-8"))["auto_na_reason"] == "parallax_declared"


# ---- real run 2026-12-05: Flow finished and billed the clip but the download failed (media-download / WireFormatError)
class FakeDownloadFails(Fake):
    def run(self, cmd):
        if cmd[:3] == ["gflow", "video", "edit"]:
            self.calls.append(list(cmd))
            err = {"type": "https://gflow-cli.dev/errors/media-download", "title": "Generated media could not be downloaded",
                   "detail": "migrated host: the clip finished but could not be read from its own route (WireFormatError)"}
            return 0, json.dumps({"status": "fail", "error": err}), ""
        return super().run(cmd)


def test_billed_but_not_downloaded_is_blocked_with_the_recovery_path_and_never_resubmitted(project):
    fake = FakeDownloadFails()
    make_bundle(project, fake)
    r = run(project, "v2v", fake)
    assert r["status"] == "BLOCKED" and r["blocked"] == "recover_download"
    assert "gflow download" in r["message"] and "Do not resubmit" in r["message"]
    assert len([c for c in fake.calls if c[:3] == ["gflow", "video", "edit"]]) == 1          # one submission only
    rec = json.loads((cd(project) / "v2v_result.json").read_text(encoding="utf-8"))
    assert rec["blocked"] == "recover_download" and rec["status"] == "BLOCKED"


def test_other_failures_stay_plain_failures(project):
    class Other(Fake):
        def run(self, cmd):
            if cmd[:3] == ["gflow", "video", "edit"]:
                self.calls.append(list(cmd))
                return 0, json.dumps({"status": "fail", "error": {"type": "https://gflow-cli.dev/errors/ui-selector-drift", "title": "Flow UI selector drift"}}), ""
            return super().run(cmd)
    fake = Other()
    make_bundle(project, fake)
    assert run(project, "v2v", fake)["status"] == "FAIL"
