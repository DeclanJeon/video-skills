"""DES-36 §12 acceptance tests 13, 14, 26-28, 30-32: --strict, --plan (backfill), --advance."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

import pre_fixtures as fx
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import stage_bridge  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = [sys.executable, str(ROOT / "scripts/stage_bridge.py")]


def tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(root).as_posix().encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([*BRIDGE, *args], capture_output=True, text=True)


def stage_names(plan: dict) -> list[str]:
    return [s["stage"] for s in plan["plan"]]


# ---- 26: script finished -> plan starts at P2
def test_plan_after_script_backfills_in_order_and_reuses_existing(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA1", register=True)
    plan = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert plan["current"] == "P2"
    assert stage_names(plan) == ["P2", "DNT", "P3", "P4", "QA2", "P5", "QA3", "ANIM", "QA-A", "P6", "QA4"]
    assert {"BRF", "BOR", "SYN", "PLT", "SCR"} <= set(plan["reuse"])
    first = plan["plan"][0]
    assert first["read"] and first["commands"] and first["exit_gates"]
    assert plan["entry"]["requires"].startswith("estimated credit")
    assert any(s["stage"] == "P5" for s in plan["stops"])


# ---- 27: orphaned CNT only
def test_plan_keeps_orphaned_artifacts_for_revalidation(tmp_path: Path) -> None:
    fx.write_stage(tmp_path, "P3")
    plan = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert plan["current"] == "P0"
    assert "03_conti/CNT.md" in plan["orphaned"]
    p3 = next(s for s in plan["plan"] if s["stage"] == "P3")
    assert "03_conti/CNT.md" in p3.get("revalidate", [])
    assert (tmp_path / "03_conti/CNT.md").is_file()


# ---- 28: replan after upstream change
def test_plan_replans_when_upstream_changes(tmp_path: Path) -> None:
    from cp2.ledger import Ledger
    fx.build(tmp_path, "P3", register=True)
    book = Ledger.load(tmp_path)
    cnt = book.artifacts["CNT"][-1]
    cnt["consumes"] = ["SCR@v1"]
    book._save(book.artifacts)
    scr = tmp_path / "01_story/SCR.md"
    scr.write_text(scr.read_text(encoding="utf-8") + "\n수정\n", encoding="utf-8")
    book.register("SCR", "01_story/SCR.md", 2, [], enforce_stage=False)
    plan = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert "CNT" in plan["stale"]
    assert plan["current"] in {"P1", "QA1", "P2", "DNT", "P3"}
    assert "P3" in stage_names(plan)


# ---- 30: pro-only request with incomplete preproduction
def test_plan_for_pro_only_reports_g0_and_asks_to_widen(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    before = tree_hash(tmp_path)
    plan = stage_bridge.build_plan(project=tmp_path, goal="pro", endpoint="full", genre=None)
    assert plan["request_scope"]["status"] == "blocked_G0"
    assert plan["request_scope"]["ask"]
    assert tree_hash(tmp_path) == before          # nothing created


# ---- 31: resumption without a progress file
def test_resume_points_at_stage_after_last_completed(tmp_path: Path) -> None:
    fx.build(tmp_path, "P2", register=True)
    p1 = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert p1["current"] == "DNT"
    fx.write_stage(tmp_path, "DNT")
    fx.register_all(tmp_path)
    p2 = stage_bridge.build_plan(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert p2["current"] == "P3"
    assert not (tmp_path / "progress.json").exists()


# ---- 32: --plan is read-only
def test_plan_and_default_modes_are_read_only(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA1", register=True)
    before = tree_hash(tmp_path)
    assert run(["--project", str(tmp_path), "--plan", "--json"]).returncode == 0
    assert run(["--project", str(tmp_path), "--json"]).returncode == 0
    assert tree_hash(tmp_path) == before


def test_plan_cli_outputs_json(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA1", register=True)
    proc = run(["--project", str(tmp_path), "--plan", "--json"])
    assert json.loads(proc.stdout)["current"] == "P2"


# ---- 13: strict
def test_strict_exit_code_3_on_gap_and_orphans(tmp_path: Path) -> None:
    fx.write_stage(tmp_path, "P3")              # orphaned CNT, nothing before
    assert run(["--project", str(tmp_path), "--json"]).returncode == 0           # default unchanged
    proc = run(["--project", str(tmp_path), "--strict", "--json"])
    assert proc.returncode == 3 and "orphaned" in proc.stderr
    gap = run(["--project", str(tmp_path), "--stage", "P7", "--goal", "post", "--strict", "--json"])
    assert gap.returncode == 3


def test_strict_passes_on_clean_incomplete_project(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    assert run(["--project", str(tmp_path), "--strict", "--json"]).returncode == 0


def test_strict_flags_unregistered_and_inline_review(tmp_path: Path) -> None:
    fx.build(tmp_path, "P1", register=True)
    fx.write_stage(tmp_path, "QA1")
    (tmp_path / "qa/QAR-1.md").write_text("verdict: PASS\nreviewer_mode: inline\n", encoding="utf-8")
    fx.write_stage(tmp_path, "P2")
    proc = run(["--project", str(tmp_path), "--strict", "--json"])
    assert proc.returncode == 3 and "inline" in proc.stderr


# ---- 14: advance
def test_advance_does_not_run_unresolvable_commands_and_does_not_advance(tmp_path: Path) -> None:
    fx.build(tmp_path, "QA1", register=True)
    before = tree_hash(tmp_path)
    result = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert result["stage"] == "P2" and result["next"] == "P2"                 # artifacts incomplete? commands only
    assert tree_hash(tmp_path) == before                                        # ledger untouched
    assert all(r["status"] in {"passed", "failed", "skipped"} for r in result["results"])


def test_advance_skips_placeholders_and_reports_reason(tmp_path: Path) -> None:
    fx.build(tmp_path, "P3", register=True)
    result = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert result["stage"] == "P4"
    skipped = [r for r in result["results"] if r["status"] == "skipped"]
    for r in skipped:
        assert "placeholder" in r["reason"] or "only python3" in r["reason"]


def test_advance_resolves_runtime_and_runs_commands_without_shell(tmp_path: Path) -> None:
    fx.build(tmp_path, "P4", skip=("QA2",), register=True)
    result = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert result["stage"] == "QA2"
    assert result["next"] == "QA2"                                             # QAR-2 missing -> no advance
    cmd = stage_bridge.run_gate_command("python3 video-preproduction-skills/scripts/timeline_check.py --index <X> --runtime <RUNTIME_S>", tmp_path)
    assert cmd["status"] == "skipped"                                           # <X> unresolved
    ok = stage_bridge.run_gate_command("python3 video-preproduction-skills/scripts/index_lint.py --project %s --stage script" % tmp_path, tmp_path)
    assert ok["status"] == "passed"
    shellish = stage_bridge.run_gate_command("python3 video-preproduction-skills/scripts/index_lint.py --project x; echo hacked", tmp_path)
    assert shellish["status"] in ("failed", "skipped")
    assert "hacked" not in " ".join(shellish.get("output_tail", []))


def test_advance_at_qa4_runs_projection_only_when_pre_complete(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fx.build(tmp_path, "P6", register=True)                                      # QAR-4 missing
    blocked = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert blocked["stage"] == "QA4" and not (tmp_path / "production-input-v1.json").exists()
    fx.write_stage(tmp_path, "QA4")
    called: list[str] = []
    monkeypatch.setattr(stage_bridge, "run_gate_command", lambda cmd, project, **k: called.append(cmd) or {"command": cmd, "status": "passed"})
    done = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert done["action"] == "entry" and any("project_pre_to_pro.py" in c for c in called)
    assert done["next"] == "credit_estimate_and_user_approval"


def test_advance_blocked_when_not_pre_complete_never_calls_projection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fx.build(tmp_path, "QA4")                                                    # complete by files, no ledger
    called: list[str] = []
    monkeypatch.setattr(stage_bridge, "run_gate_command", lambda cmd, project, **k: called.append(cmd) or {"status": "passed"})
    result = stage_bridge.advance(project=tmp_path, goal="final", endpoint="full", genre=None)
    assert result["action"] == "blocked" and called == []
