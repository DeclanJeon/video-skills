from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "scripts" / "directing_compiler.py"
PLAN_CHECK = ROOT / "scripts" / "plan_check.py"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "directing_romance_90s.md"


def run_compiler(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(COMPILER), *args], capture_output=True, text=True, cwd=str(ROOT))


def run_plan_check(project: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(PLAN_CHECK), "--project", str(project), *extra],
        capture_output=True, text=True, cwd=str(ROOT),
    )


def make_project(tmp_path: Path) -> tuple[Path, dict]:
    project = tmp_path / "proj"
    (project / "02_bible").mkdir(parents=True)
    (project / "04_board").mkdir(parents=True)
    plan_path = project / "02_bible" / "DIRECTING_PLAN.json"
    proc = run_compiler(
        "plan", "--request", "로맨스 판타지 90초 세로 드라마",
        "--profile", "romance_fantasy", "--script", str(FIXTURE),
        "--format", "micro_drama", "--aspect", "r9_16", "--duration", "90",
        "--out", str(plan_path),
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    sha = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    write_board(project, plan)
    (project / "ledger.json").write_text(json.dumps({
        "schema_version": 1,
        "artifacts": {"DPLAN": [{
            "version": 1, "path": "02_bible/DIRECTING_PLAN.json", "sha256": sha,
            "consumes": [], "status": "current",
        }]},
    }, ensure_ascii=False), encoding="utf-8")
    (project / "04_board" / "index-header.json").write_text(json.dumps({
        "DPLAN": "DPLAN@v1", "runtime_s": 90.0, "aspect": "r9_16", "fps": 24,
    }), encoding="utf-8")
    return project, plan


def write_board(project: Path, plan: dict, variant: str = "ok") -> None:
    beats = plan["beats"]
    rows = ["cut,t_start,t_end,beats"]
    for i, b in enumerate(beats):
        ref = b["beat_ref"]
        if variant == "version" and i == 0:
            ref = ref.replace("@v1", "@v2")
        if variant == "unknown" and i == 0:
            ref = "PLT@v1.B99"
        tag = "PLT@v9.B99" if variant == "unknown" and i == 0 else ref
        rows.append(f"C{i+1:03d},{b['t_start']},{b['t_end']},{tag}")
    if variant == "cuts":
        rows.pop()
    (project / "04_board" / "index.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")


def test_skip_when_no_dplan(tmp_path):
    project = tmp_path / "empty"
    project.mkdir()
    proc = run_plan_check(project, "--plan", "02_bible/DIRECTING_PLAN.json", "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] is True and data["skipped"] is True


def test_plan_check_pass(tmp_path):
    project, _ = make_project(tmp_path)
    proc = run_plan_check(project, "--plan", "02_bible/DIRECTING_PLAN.json", "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] is True and data["codes"] == []


def test_plan_check_dc10_cuts_mismatch(tmp_path):
    project, plan = make_project(tmp_path)
    write_board(project, plan, variant="cuts")
    proc = run_plan_check(project, "--plan", "02_bible/DIRECTING_PLAN.json", "--json")
    assert proc.returncode == 1
    data = json.loads(proc.stdout)
    assert data["codes"][0]["code"] == "DC-10"


def test_plan_check_dc10_hash_mismatch(tmp_path):
    project, _ = make_project(tmp_path)
    plan_file = project / "02_bible" / "DIRECTING_PLAN.json"
    plan_file.write_text(plan_file.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    proc = run_plan_check(project, "--plan", "02_bible/DIRECTING_PLAN.json", "--json")
    assert proc.returncode == 1
    assert any(c["code"] == "DC-10" for c in json.loads(proc.stdout)["codes"])


def test_plan_check_dc10_runtime_tolerance(tmp_path):
    project, _ = make_project(tmp_path)
    header = json.loads((project / "04_board" / "index-header.json").read_text(encoding="utf-8"))
    header["runtime_s"] = 70.0
    (project / "04_board" / "index-header.json").write_text(json.dumps(header), encoding="utf-8")
    proc = run_plan_check(project, "--plan", "02_bible/DIRECTING_PLAN.json", "--json")
    assert proc.returncode == 1


def test_plan_check_dc10_unknown_beat_reference(tmp_path):
    project, plan = make_project(tmp_path)
    write_board(project, plan, variant="unknown")
    proc = run_plan_check(project, "--plan", "02_bible/DIRECTING_PLAN.json", "--json")
    assert proc.returncode == 1


def test_plan_check_version_difference_is_warning(tmp_path):
    project, plan = make_project(tmp_path)
    write_board(project, plan, variant="version")
    proc = run_plan_check(project, "--plan", "02_bible/DIRECTING_PLAN.json", "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] is True and data["warnings"]


def test_plan_check_input_error_exit2(tmp_path):
    project, _ = make_project(tmp_path)
    proc = run_plan_check(project, "--plan", "02_bible/MISSING.json", "--json")
    assert proc.returncode == 2
    proc2 = run_plan_check(tmp_path / "no_such_project", "--plan", "02_bible/DIRECTING_PLAN.json")
    assert proc2.returncode == 2
