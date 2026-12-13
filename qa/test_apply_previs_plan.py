"""DES-60 P4: the plan applier is a dry-run-first, director-only writer that never auto-applies risk or unsupported cuts."""
import csv
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts"), str(_ROOT / "video-preproduction-skills" / "tests")]

import apply_previs_plan as app  # noqa: E402
from previs_v2v import planner  # noqa: E402

SPEC = {"fps": 24, "shots": [{"id": "C1", "duration_frames": 120, "camera": {"lens_mm": 35, "keyframes": [
    {"frame": 0, "position": [0, -6, 1.6], "target": [0, 0, 1.5]}, {"frame": 119, "position": [0, -3, 1.6], "target": [0, 0, 1.5]}]}}]}


def board(tmp_path, rows):
    b = tmp_path / "04_board"
    (b / "previs" / "intent").mkdir(parents=True)
    (b / "previs" / "specs").mkdir(parents=True)
    (b / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9", "production_tier": "studio_full"}))
    with (b / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "t_start", "t_end", "render_mode", "previs_ref"])
        w.writeheader()
        w.writerows(rows)
    return tmp_path


def row(cut, t0=0, t1=5, mode="", ref=""):
    return {"cut": cut, "t_start": t0, "t_end": t1, "render_mode": mode, "previs_ref": ref}


def intent(project, cut, **kw):
    (project / f"04_board/previs/intent/{cut}.json").write_text(json.dumps({"format": "previs-intent/1", "cut": cut, **kw}))


def cells(project):
    with (project / "04_board/index.csv").open(newline="", encoding="utf-8") as f:
        return {r["cut"]: (r["render_mode"], r["previs_ref"]) for r in csv.DictReader(f)}


@pytest.fixture
def project(tmp_path):
    p = board(tmp_path, [row("C1", 0, 5, ref="CAM-01@v1"), row("C2", 5, 10), row("C3", 10, 15), row("C4", 15, 20), row("C5", 20, 25)])
    (p / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(SPEC))
    intent(p, "C1", camera={"move": "dolly", "magnitude": "large"})                              # recommended, spec ready
    intent(p, "C2", camera={"move": "dolly", "magnitude": "large"})                              # recommended, but no spec yet
    intent(p, "C3", risk=["fast_action"], subjects=[{"id": "a", "motion": "run"}])               # risk_review
    intent(p, "C4", camera={"move": "static"})                                                   # not_needed
    return p


def test_dry_run_reports_changes_and_touches_nothing(project):
    before = (project / "04_board/index.csv").read_bytes()
    out = app.apply(project)
    assert out["applied"] is False and out["changes"] == [{"cut": "C1", "field": "render_mode", "from": "", "to": "previs_v2v"}]
    assert (project / "04_board/index.csv").read_bytes() == before


def test_apply_patches_only_ready_required_or_recommended_cuts(project):
    out = app.apply(project, write=True)
    assert out["applied"] is True
    got = cells(project)
    assert got["C1"] == ("previs_v2v", "CAM-01@v1")
    assert all(got[c] == ("", "") for c in ("C2", "C3", "C4", "C5"))          # no spec / risk / not needed / no signal


def test_skipped_list_explains_why_c2_and_c3_were_left_alone(project):
    skipped = {s["cut"]: s for s in app.compute(project)["skipped"]}
    assert "camera spec" in skipped["C2"]["why"] and skipped["C3"]["verdict"] == "risk_review"


def test_apply_is_idempotent(project):
    app.apply(project, write=True)
    assert app.apply(project, write=True)["changes"] == []


def test_stale_written_plan_is_refused(project):
    planner.write_plan(project, planner.plan_project(project))
    intent(project, "C1", camera={"move": "static"})                      # inputs change after the plan was written
    out = app.apply(project, write=True)
    assert out["applied"] is False and "stale" in out["error"]


def test_fresh_written_plan_is_accepted(project):
    planner.write_plan(project, planner.plan_project(project))
    assert app.apply(project, write=True)["applied"] is True


def test_failed_lint_reverts_the_board(project):
    before = (project / "04_board/index.csv").read_bytes()
    out = app.apply(project, write=True, lint=lambda p: [{"severity": "error", "code": "IX99", "message": "broken"}])
    assert out["applied"] is False and "reverted" in out["error"]
    assert (project / "04_board/index.csv").read_bytes() == before


def test_unsupported_cuts_are_never_patched(tmp_path):
    p = board(tmp_path, [row("C1", 0, 2, ref="CAM-01@v1")])                  # 2 s: outside plate range
    (p / "04_board/previs/specs/CAM-01@v1.json").write_text(json.dumps(SPEC))
    intent(p, "C1", complex_motion_clips=["fight_sword"])
    out = app.apply(p, write=True)
    assert out["applied"] is False and cells(p)["C1"] == ("", "CAM-01@v1")


def test_missing_columns_are_added_on_apply(tmp_path):
    p = tmp_path
    b = p / "04_board"
    (b / "previs" / "intent").mkdir(parents=True)
    (b / "previs" / "specs").mkdir(parents=True)
    (b / "index-header.json").write_text(json.dumps({"fps": 24, "aspect": "16:9"}))
    (b / "index.csv").write_text("cut,t_start,t_end,previs_ref\nC1,0,5,CAM-01@v1\n")
    (b / "previs/specs/CAM-01@v1.json").write_text(json.dumps(SPEC))
    intent(p, "C1", camera={"move": "dolly", "magnitude": "large"})
    assert app.apply(p, write=True)["applied"] is True and cells(p)["C1"] == ("previs_v2v", "CAM-01@v1")
