"""Sharded parallel pytest: balanced, complete (no test lost), honest about failures, temp dir off tmpfs."""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "qa"))

import parallel_pytest as pp  # noqa: E402

PY = (sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider")


def _project(tmp: Path, bodies: dict[str, str]) -> list[str]:
    (tmp / "tests").mkdir(parents=True)
    names = []
    for name, body in bodies.items():
        (tmp / "tests" / name).write_text(body, encoding="utf-8")
        names.append(f"tests/{name}")
    return sorted(names)


def test_partition_is_complete_disjoint_and_balanced() -> None:
    files = [f"t{i}.py" for i in range(10)]
    weights = {"t0.py": 100.0, "t1.py": 60.0, "t2.py": 50.0}
    shards = pp.partition(files, weights, default=4.0, k=3)
    assert sorted(f for s in shards for f in s) == files
    assert all(shards) and len(shards) == 3
    loads = [sum(weights.get(f, 4.0) for f in s) for s in shards]
    assert shards[0] == ["t0.py"] and max(loads) - min(loads) <= 40.0
    assert pp.partition(files, weights, 4.0, 3) == shards     # deterministic


def test_partition_never_returns_empty_shards() -> None:
    assert pp.partition(["a.py", "b.py"], {}, 4.0, 5) == [["a.py"], ["b.py"]]


def test_run_parallel_passes_and_merges_junit(tmp_path: Path) -> None:
    files = _project(tmp_path / "p", {f"test_{c}.py": f"def test_{c}1():\n    pass\n\ndef test_{c}2():\n    pass\n" for c in "abcd"})
    res = pp.run_parallel(tmp_path / "p", files, PY, 3, {}, 4.0, tmp_path / "tmp", tmp_path / "logs", "g")
    assert res.ok and "8 passed" in res.summary and "3 shards" in res.summary
    tests = list(ET.fromstring(res.junit_path.read_bytes()).iter("testcase"))
    assert len(tests) == 8 and len({(t.get("classname"), t.get("name")) for t in tests}) == 8


def test_one_failing_shard_fails_the_whole_run_but_others_finish(tmp_path: Path) -> None:
    files = _project(tmp_path / "p", {"test_a.py": "def test_a():\n    pass\n", "test_b.py": "def test_b():\n    assert False\n", "test_c.py": "def test_c():\n    pass\n"})
    res = pp.run_parallel(tmp_path / "p", files, PY, 3, {}, 4.0, tmp_path / "tmp", tmp_path / "logs", "g")
    assert not res.ok and "FAILED" in res.summary.upper()
    assert len(list(ET.fromstring(res.junit_path.read_bytes()).iter("testcase"))) == 3


def test_lost_tests_are_detected(tmp_path: Path) -> None:
    files = _project(tmp_path / "p", {"test_a.py": "def test_a():\n    pass\n", "test_b.py": "def test_b():\n    pass\n"})
    res = pp.run_parallel(tmp_path / "p", files, PY, 2, {}, 4.0, tmp_path / "tmp", tmp_path / "logs", "g",
                          _collect_override=lambda: 99)
    assert not res.ok and "collected 99" in res.summary


def test_shards_use_the_dedicated_tmpdir_and_it_is_removed(tmp_path: Path) -> None:
    probe = "import os\n\ndef test_tmp():\n    assert os.environ['TMPDIR'].startswith(os.environ['EXPECT'])\n"
    files = _project(tmp_path / "p", {"test_a.py": probe})
    tmp_root = tmp_path / "tmp"
    res = pp.run_parallel(tmp_path / "p", files, PY, 1, {}, 4.0, tmp_root, tmp_path / "logs", "g", extra_env={"EXPECT": str(tmp_root)})
    assert res.ok
    assert not any(tmp_root.glob("*"))


def test_merge_junit_rejects_duplicate_testcases(tmp_path: Path) -> None:
    one = tmp_path / "1.xml"
    one.write_text('<testsuites><testsuite><testcase classname="m" name="t"/></testsuite></testsuites>', encoding="utf-8")
    with pytest.raises(ValueError):
        pp.merge_junit([one, one], tmp_path / "out.xml")


def test_load_weights_handles_missing_file(tmp_path: Path) -> None:
    assert pp.load_weights(tmp_path / "nope.json") == ({}, 4.0)
    p = tmp_path / "w.json"
    p.write_text('{"default": 7, "files": {"tests/a.py": 10}}', encoding="utf-8")
    assert pp.load_weights(p) == ({"tests/a.py": 10.0}, 7.0)


def test_collect_all_detects_a_test_file_outside_the_shard_files(tmp_path: Path) -> None:
    proj = tmp_path / "p"
    files = _project(proj, {"test_a.py": "def test_a():\n    pass\n", "extra_test.py": "def test_extra():\n    pass\n"})
    (proj / "pytest.ini").write_text("[pytest]\ntestpaths = tests\n", encoding="utf-8")
    shard_files = [f for f in files if f.endswith("test_a.py")]          # glob missed extra_test.py
    res = pp.run_parallel(proj, shard_files, PY, 1, {}, 4.0, tmp_path / "t", tmp_path / "l", "g", collect_all=True)
    assert not res.ok and "collected 2" in res.summary
