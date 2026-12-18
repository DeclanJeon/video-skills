"""DES-73 §3.2: look-frame choice record (`02_bible/look/look-frames.json`) and the ask/delegated/skip decision."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "video-preproduction-skills" / "scripts")]

import look_frames as lf  # noqa: E402
import direction_brief as db  # noqa: E402


def png(path: Path, payload: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


def frames(base: Path | None = None, n: int = 2, files: bool = True) -> dict:
    options = []
    for i, oid in enumerate("ABC"[:n]):
        rel = f"02_bible/look/SF-{oid}.png"
        sha = png(base / rel, f"frame {oid}".encode()) if base is not None and files else "0" * 64
        options.append({"id": oid, "label": f"룩 {oid}", "delta": {"color_temp": "warm" if i == 0 else "cool"}, "path": rel, "sha256": sha})
    return {"schema": "look-frames-v1", "beat": "B04", "composition_ref": "REF-LOC-01", "options": options, "selection": None}


def codes(findings: list[dict]) -> list[str]:
    return [f["code"] for f in findings]


def write(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts/look_frames.py"), *args], capture_output=True, text=True)


def test_valid_frames_pass(tmp_path):
    assert lf.validate(frames(tmp_path), tmp_path) == []
    assert lf.validate(frames(), None) == []                       # without a base directory only the structure is checked


def test_schema_and_selection_codes():
    assert codes(lf.validate({"schema": "x"}, None)) == ["LF01"]
    assert "LF01" in codes(lf.validate({**frames(), "beat": ""}, None))


@pytest.mark.parametrize("n", [1, 4])
def test_option_count_is_lf02(n):
    data = frames()
    data["options"] = [dict(frames()["options"][0], id=f"O{i}") for i in range(n)]
    assert "LF02" in codes(lf.validate(data, None))


def test_missing_file_and_sha_mismatch_are_lf02(tmp_path):
    data = frames(tmp_path)
    (tmp_path / data["options"][0]["path"]).unlink()
    assert any(f["code"] == "LF02" and "missing" in f["message"] for f in lf.validate(data, tmp_path))
    data2 = frames(tmp_path / "b")
    (tmp_path / "b" / data2["options"][1]["path"]).write_bytes(b"changed")
    assert any(f["code"] == "LF02" and "sha256" in f["message"] for f in lf.validate(data2, tmp_path / "b"))


def test_select_records_and_rejects_unknown_option():
    data = lf.select(frames(), "B", source="choice", raw="B로 해줘")
    assert data["selection"]["option"] == "B" and data["selection"]["raw_user_text"] == "B로 해줘" and data["selection"]["selected_at"]
    with pytest.raises(ValueError) as err:
        lf.select(frames(), "Z", source="choice", raw="Z")
    assert "LF03" in str(err.value)


def test_delegated_requires_rule_and_assumed_is_rejected():
    with pytest.raises(ValueError):
        lf.select(frames(), "A", source="delegated", raw="알아서")
    assert lf.select(frames(), "A", source="delegated", raw="알아서", rule="gdp-nearest")["selection"]["rule"] == "gdp-nearest"
    with pytest.raises(ValueError):
        lf.select(frames(), "A", source="assumed", raw="x")


def brief(project: Path, **axis3) -> None:
    project.mkdir(parents=True, exist_ok=True)
    b = db.skeleton(request="x", skill_mode=axis3.pop("skill_mode", "guided"))
    if "source" in axis3:
        b["axes"]["format_style"] = {"value": "v", "source": axis3["source"], "confidence": 1, "evidence": [], "structured": {}}
    if "endpoint" in axis3:
        b["axes"]["constraints_endpoint"] = {"value": axis3["endpoint"], "source": "explicit", "confidence": 1, "evidence": [], "structured": {}}
    write(db.brief_path(project), b)


def test_select_before_project_then_persist(tmp_path):
    base = tmp_path / "tmp"
    data = frames(base)
    path = write(base / "look-frames.json", data)
    assert cli("select", "--file", str(path), "--option", "B", "--source", "choice", "--raw", "B").returncode == 0
    proj = tmp_path / "proj"
    brief(proj)
    for opt in data["options"]:                                       # frames were rendered into the temp folder; persist copies them next to the record
        png(proj / opt["path"], (base / opt["path"]).read_bytes())
    proc = cli("persist", "--file", str(path), "--project", str(proj))
    assert proc.returncode == 0, proc.stderr
    saved = json.loads((proj / "02_bible/look/look-frames.json").read_text(encoding="utf-8"))
    assert saved["selection"]["option"] == "B"
    b = json.loads(db.brief_path(proj).read_text(encoding="utf-8"))
    assert b["axes"]["format_style"]["structured"]["look_ref"] == "02_bible/look/look-frames.json#B"
    assert b["history"][-1]["axis"] == "format_style" and b["history"][-1]["source"] == "choice"


def test_persist_refuses_overwrite_without_force(tmp_path):
    proj = tmp_path / "proj"
    write(proj / "02_bible/look/look-frames.json", frames())
    other = write(tmp_path / "o.json", frames(n=3))
    assert cli("persist", "--file", str(other), "--project", str(proj)).returncode == 1
    assert cli("persist", "--file", str(other), "--project", str(proj), "--force").returncode == 0


def decide(project: Path, **kw) -> dict:
    out = lf.decide(project, **kw)
    assert out["mode"] in ("ask", "delegated", "skip") and out["reason"]
    return out


def test_decide_modes(tmp_path):
    p = tmp_path / "a"
    brief(p)
    assert decide(p)["mode"] == "ask"
    brief(tmp_path / "b", skill_mode="expert")
    assert decide(tmp_path / "b")["mode"] == "skip"
    brief(tmp_path / "c", source="delegated")
    assert decide(tmp_path / "c")["mode"] == "delegated"
    brief(tmp_path / "d", endpoint="script")
    assert decide(tmp_path / "d")["mode"] == "skip"
    brief(tmp_path / "e")
    assert decide(tmp_path / "e", route="R-CAPTION-ONLY")["mode"] == "skip"
    brief(tmp_path / "f")
    write(tmp_path / "f/00_brief/index.json", {"story_mode": "none"})
    assert decide(tmp_path / "f")["mode"] == "skip"
    brief(tmp_path / "g")
    write(tmp_path / "g/02_bible/look/look-frames.json", lf.select(frames(), "A", source="choice", raw="A"))
    assert decide(tmp_path / "g")["mode"] == "skip" and "already" in decide(tmp_path / "g")["reason"]


def test_decide_without_a_brief_asks(tmp_path):
    assert decide(tmp_path)["mode"] == "ask"


def test_cli_validate_exit_codes(tmp_path):
    good = write(tmp_path / "g.json", frames())
    assert cli("validate", "--file", str(good)).returncode == 0
    bad = write(tmp_path / "b.json", frames(n=1))
    proc = cli("validate", "--file", str(bad), "--json")
    assert proc.returncode == 1 and "LF02" in proc.stdout
    assert json.loads(cli("decide", "--project", str(tmp_path)).stdout)["mode"] == "ask"
