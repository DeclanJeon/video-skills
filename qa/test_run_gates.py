"""run_gates: executes declared gates, keeps going after a failure, prints a result table, exit 1 on any failure."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "qa"))

import gate_checks  # noqa: E402
import run_gates  # noqa: E402
from gate_config import Gate, load_gates  # noqa: E402


def _gate(name: str, code: str, tier: str = "quick") -> Gate:
    return Gate(name=name, tier=tier, cwd=".", cmd=(sys.executable, "-c", code), covers=())


def test_run_gate_ok_and_failure_are_logged(tmp_path: Path) -> None:
    good = run_gates.run_gate(_gate("good", "print('fine')"), tmp_path, tmp_path / "logs")
    bad = run_gates.run_gate(_gate("bad", "import sys; print('boom'); sys.exit(3)"), tmp_path, tmp_path / "logs")
    assert good.ok and good.summary == "fine" and (tmp_path / "logs" / "good.log").is_file()
    assert not bad.ok and bad.summary == "boom"


def test_select_tiers_and_only() -> None:
    gates = (_gate("a", "pass"), _gate("b", "pass", "full"))
    assert [g.name for g in run_gates.select(gates, "quick", None)] == ["a"]
    assert [g.name for g in run_gates.select(gates, "full", None)] == ["a", "b"]
    assert [g.name for g in run_gates.select(gates, "full", ["b"])] == ["b"]
    with pytest.raises(SystemExit):
        run_gates.select(gates, "full", ["nope"])


def test_main_keeps_going_after_a_failure_and_returns_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = tmp_path / "gates.toml"
    cfg.write_text(
        f'[[gate]]\nname="first"\ntier="quick"\ncwd="."\ncmd=["{sys.executable}","-c","import sys;sys.exit(2)"]\ncovers=[]\n'
        f'[[gate]]\nname="second"\ntier="quick"\ncwd="."\ncmd=["{sys.executable}","-c","print(1)"]\ncovers=[]\n', encoding="utf-8")
    code = run_gates.main(["--quick", "--config", str(cfg), "--root", str(tmp_path), "--log-dir", str(tmp_path / "l")])
    out = capsys.readouterr().out
    assert code == 1 and "first" in out and "second" in out and "FAIL" in out and "PASS" in out


def _fake_package(tmp_path: Path, payload: dict) -> Path:
    (tmp_path / "scripts").mkdir(parents=True)
    (tmp_path / "scripts" / "check_skills.py").write_text(f"import json;print(json.dumps({payload!r}))\n", encoding="utf-8")
    (tmp_path / "scripts" / "check_package.py").write_text(f"import json;print(json.dumps({payload!r}))\n", encoding="utf-8")
    (tmp_path / "scripts" / "check_acceptance.py").write_text(f"import json;print(json.dumps({payload!r}))\n", encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("kind,good,bad", [
    ("check-skills", {"findings": []}, {"findings": ["x"]}),
    ("check-package", {"findings": [], "ok": True, "issues": []}, {"ok": False, "issues": ["x"]}),
    ("check-acceptance", {"ok": True, "issues": []}, {"ok": False, "issues": ["stale"]}),
])
def test_gate_checks_judge_json(tmp_path: Path, kind: str, good: dict, bad: dict) -> None:
    assert gate_checks.main([kind, str(_fake_package(tmp_path / "g", good))]) == 0
    shutil.rmtree(tmp_path / "g")
    assert gate_checks.main([kind, str(_fake_package(tmp_path / "g", bad))]) == 1


def test_real_gate_commands_are_runnable_executables() -> None:
    for gate in load_gates():
        assert shutil.which(gate.cmd[0]), (gate.name, gate.cmd[0])


def test_parallel_gate_runs_sharded_and_serial_flag_disables_it(tmp_path: Path) -> None:
    proj = tmp_path / "proj" / "tests"
    proj.mkdir(parents=True)
    for c in "abc":
        (proj / f"test_{c}.py").write_text(f"def test_{c}():\n    pass\n", encoding="utf-8")
    cfg = tmp_path / "gates.toml"
    py = f'"{sys.executable}","-m","pytest","-q","--no-header","-p","no:cacheprovider"'
    cfg.write_text(f'[[gate]]\nname="p"\ntier="full"\ncwd="proj"\ncmd=[{py}]\ncovers=[]\nparallel=3\nshard_glob="tests/test_*.py"\n', encoding="utf-8")
    common = ["--full", "--config", str(cfg), "--root", str(tmp_path), "--log-dir", str(tmp_path / "l")]
    env_tmp = str(tmp_path / "gt")
    import os
    os.environ["VIDEO_SKILLS_GATE_TMP"] = env_tmp
    try:
        assert run_gates.main(common) == 0
        assert (tmp_path / "l" / "p.junit.xml").is_file() and (tmp_path / "l" / "p.shard0.log").is_file()
        (tmp_path / "l" / "p.junit.xml").unlink()
        assert run_gates.main([*common, "--serial"]) == 0
        assert not (tmp_path / "l" / "p.junit.xml").exists()      # serial path does not shard
    finally:
        del os.environ["VIDEO_SKILLS_GATE_TMP"]


def test_real_post_gate_is_declared_parallel_with_existing_weights() -> None:
    post = next(g for g in load_gates() if g.name == "post-pytest")
    assert post.parallel >= 2 and post.shard_glob == "tests/test_*.py"
    assert (ROOT / post.weights).is_file()
