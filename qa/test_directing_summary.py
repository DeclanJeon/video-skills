"""DES-73 §3.4: the directing preview card attached to the credit notice. A derived view; it changes no approval basis."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "video-preproduction-skills" / "scripts")]

import directing_summary as ds  # noqa: E402


def _lint_fixtures():
    path = ROOT / "video-preproduction-skills/tests/test_story_lint.py"
    spec = importlib.util.spec_from_file_location("_story_lint_fixtures2", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("_story_lint_fixtures2", mod)
    spec.loader.exec_module(mod)
    return mod


BLOCK = {"visual_contract": 1, "spine": "방이 좁아진다",
         "axes": [{"axis": "shot_scale", "follows": "story.intensity", "curve": "rise", "start": "MS", "end": "ECU", "reason": "압박"},
                  {"axis": "color_temp", "follows": "value:신뢰", "curve": "break", "break_at": "B04", "start": "warm", "end": "cool", "reason": "반전"}],
         "key_beats": [], "contrast_affinity": [], "color_script": [{"scenes": ["S01"], "look": "LOOK-01", "temp": "warm", "sat": "mid", "key_side": "left", "mood": "평온"}]}


def complete(tmp: Path) -> Path:
    fx = _lint_fixtures()
    root = fx.clean(tmp)
    (root / "03_conti").mkdir(exist_ok=True)
    (root / "03_conti/DNT.md").write_text("# DNT\n\n## visual_progression\n\n```json\n" + json.dumps(BLOCK, ensure_ascii=False) + "\n```\n", encoding="utf-8")
    (root / "04_board").mkdir(exist_ok=True)
    rows = ["cut,t_start,t_end,beats,join_relation,transition_in,transition_out,shot_size,cut_motive",
            "S01-C01,0,4,PLT@v1.B01,,cut,cut,MS,",
            "S01-C02,4,30,PLT@v1.B02,,cut,cut,MCU,",
            "S02-C01,30,40,PLT@v1.B03,,cut,smash_cut,CU,story",
            "S02-C02,40,48,PLT@v1.B04,,cut,dissolve,ECU,emotion",
            "S03-C01,48,54,PLT@v1.B05,,cut,fade_black,CU,story",
            "S03-C02,54,58,PLT@v1.B06,,cut,whip_pan,CU,rhythm"]
    (root / "04_board/index.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (root / "02_bible/look").mkdir(parents=True)
    (root / "02_bible/look/look-frames.json").write_text(json.dumps({
        "schema": "look-frames-v1", "beat": "B03", "composition_ref": "REF-LOC-01",
        "options": [{"id": "A", "label": "따뜻한 위선", "delta": {}, "path": "a.png", "sha256": "0"}, {"id": "B", "label": "차가운 고립", "delta": {}, "path": "b.png", "sha256": "0"}],
        "selection": {"option": "B", "source": "choice", "raw_user_text": "B", "selected_at": "t"}}, ensure_ascii=False), encoding="utf-8")
    (root / "06_animatic/v02").mkdir(parents=True)
    (root / "06_animatic/v01").mkdir(parents=True)
    (root / "06_animatic/v02/animatic.mp4").write_bytes(b"x")
    return root


def test_summary_survives_missing_inputs(tmp_path):
    s = ds.build(tmp_path)
    assert "찾지 못했다" in s["lines"][0] and any("애니매틱 미빌드" in ln for ln in s["lines"])
    assert subprocess.run([sys.executable, str(ROOT / "scripts/directing_summary.py"), "--project", str(tmp_path)], capture_output=True).returncode == 0
    assert subprocess.run([sys.executable, str(ROOT / "scripts/directing_summary.py"), "--project", str(tmp_path / "nope")], capture_output=True).returncode == 2


def test_summary_lines_for_a_complete_fixture(tmp_path):
    s = ds.build(complete(tmp_path))
    text = "\n".join(s["lines"])
    assert s["lines"][0].startswith("연출 미리보기 —") and "58초" in s["lines"][0]
    for needle in ("애니매틱  :", "06_animatic/v02/animatic.mp4", "감정 흐름 :", "화면 변화 :", "핵심 전환 :", "룩        :", "B 차가운 고립", "남은 경고 :"):
        assert needle in text, needle
    assert s["look"] == "B 차가운 고립" and s["animatic"].endswith("v02/animatic.mp4")
    assert "구조" in text and "시각 진행" in text and "전환" in text and "점멸" in text


def test_visual_change_lines_follow_declared_axes(tmp_path):
    s = ds.build(complete(tmp_path))
    joined = " / ".join(s["visual_change"])
    assert "샷 크기 MS→ECU" in joined and "색온도 warm→cool" in joined and "B04" in joined


def test_key_transitions_limited_to_three_and_prioritised(tmp_path):
    root = complete(tmp_path)
    with (root / "04_board/index.csv").open("a", encoding="utf-8") as fh:
        fh.write("S02-C03,40,41,PLT@v1.B03,,cut,dissolve,CU,story\n")          # a second turn-beat cut: four candidates, three slots
    keys = ds.build(root)["key_transitions"]
    assert [(k["cut"], k["transition"]) for k in keys] == [("S02-C01", "smash_cut"), ("S03-C01", "fade_black"), ("S02-C03", "dissolve")]      # board order of the three highest-priority candidates
    assert all(k["motive"] for k in keys)                          # the button cut's whip_pan lost to higher-priority beats
    assert "crisis" not in {k.get("function") for k in keys}


def test_write_goes_into_latest_animatic_dir(tmp_path):
    root = complete(tmp_path)
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/directing_summary.py"), "--project", str(root), "--write"], capture_output=True, text=True)
    assert proc.returncode == 0
    target = root / "06_animatic/v02/directing-summary.md"
    assert target.is_file() and target.read_text(encoding="utf-8").startswith("연출 미리보기")
    assert not (root / "06_animatic/v01/directing-summary.md").exists()


def test_write_without_animatic_dir_uses_the_parent(tmp_path):
    root = _lint_fixtures().clean(tmp_path)
    ds.write(root, ds.build(root))
    assert (root / "06_animatic/directing-summary.md").is_file()


def test_json_output_matches_lines(tmp_path):
    root = complete(tmp_path)
    out = json.loads(subprocess.run([sys.executable, str(ROOT / "scripts/directing_summary.py"), "--project", str(root), "--json"], capture_output=True, text=True).stdout)
    assert out["lines"] == ds.build(root)["lines"]


def test_write_adds_only_the_summary_file_and_never_touches_credit_records(tmp_path):
    import hashlib

    root = complete(tmp_path)
    (root / "credit-estimate-v1.json").write_text('{"approval_basis": "abc"}', encoding="utf-8")

    def snap() -> dict[str, str]:
        return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}

    before = snap()
    subprocess.run([sys.executable, str(ROOT / "scripts/directing_summary.py"), "--project", str(root), "--write"], check=True, capture_output=True)
    after = snap()
    assert set(after) - set(before) == {"06_animatic/v02/directing-summary.md"}
    assert {k: v for k, v in after.items() if k in before} == before
    assert (root / "credit-estimate-v1.json").read_text(encoding="utf-8") == '{"approval_basis": "abc"}'
