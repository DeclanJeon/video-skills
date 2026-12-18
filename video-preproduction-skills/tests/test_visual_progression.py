"""DES-73 §3.1: the visual progression map (DNT#visual_progression) and its checker VP01-VP07 (warning mode)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

PRE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PRE / "scripts"))

import visual_progression_check as vp  # noqa: E402

PLT = """## B01
function: hook
value: 평온 + → +
## B02
function: escalation
value: 신뢰 + → -
## B03
function: turn
value: 신뢰 - → -
## B04
function: crisis
value: 정의 - → ±
## B05
function: climax
value: 정의 ± → +
"""

BLOCK = {
    "visual_contract": 1, "spine": "방이 좁아진다",
    "axes": [{"axis": "shot_scale", "follows": "story.intensity", "curve": "rise", "start": "MS", "end": "ECU", "reason": "압박"},
             {"axis": "color_temp", "follows": "value:신뢰", "curve": "break", "break_at": "B04", "start": "warm", "end": "cool", "reason": "반전"}],
    "key_beats": [{"beat": "B04", "intent": "가장 좁은 지점", "targets": {"shot_scale": "ECU"}}],
    "contrast_affinity": [{"axis": "space", "from": "B01", "to": "B04", "kind": "affinity", "purpose": "답답함"}],
    "color_script": [{"scenes": ["S01"], "look": "LOOK-01", "temp": "warm", "sat": "mid", "key_side": "left", "mood": "평온"}],
}


def project(tmp: Path, block: dict | str | None = BLOCK, plt: str | None = PLT, board: str | None = None, extra_dnt: str = "", wld: str | None = None, index: dict | None = None) -> Path:
    (tmp / "03_conti").mkdir(parents=True, exist_ok=True)
    body = "# DNT\n" + extra_dnt
    if block is not None:
        raw = block if isinstance(block, str) else json.dumps(block, ensure_ascii=False)
        body += f"\n## visual_progression\n\n```json\n{raw}\n```\n"
    (tmp / "03_conti/DNT.md").write_text(body, encoding="utf-8")
    if plt is not None:
        (tmp / "01_story").mkdir(exist_ok=True)
        (tmp / "01_story/PLT.md").write_text(plt, encoding="utf-8")
    if board is not None:
        (tmp / "04_board").mkdir(exist_ok=True)
        (tmp / "04_board/index.csv").write_text(board, encoding="utf-8")
    if wld is not None:
        (tmp / "02_bible").mkdir(exist_ok=True)
        (tmp / "02_bible/WLD.md").write_text(wld, encoding="utf-8")
    if index is not None:
        (tmp / "00_brief").mkdir(exist_ok=True)
        (tmp / "00_brief/index.json").write_text(json.dumps(index), encoding="utf-8")
    return tmp


def codes(findings: list[dict]) -> list[str]:
    return [f["code"] for f in findings]


def edit(**changes) -> dict:
    data = json.loads(json.dumps(BLOCK, ensure_ascii=False))
    data.update(changes)
    return data


def test_no_contract_means_silence(tmp_path):
    assert vp.check(project(tmp_path, block=None, plt=None), "all") == []
    assert vp.check(tmp_path / "empty", "all") == []


def test_clean_block_has_no_dnt_findings(tmp_path):
    assert vp.check(project(tmp_path), "dnt") == []


def test_contract_without_block_is_vp01(tmp_path):
    assert codes(vp.check(project(tmp_path, block=None, extra_dnt="\nvisual_contract: 1\n"), "dnt")) == ["VP01"]
    assert codes(vp.check(project(tmp_path / "b", block="{bad"), "dnt")) == ["VP01"]


def test_axis_count_limits_and_micro_limit(tmp_path):
    five = [dict(BLOCK["axes"][0], axis=a) for a in ("shot_scale", "lens", "camera_height", "contrast", "space")]
    assert "VP01" in codes(vp.check(project(tmp_path / "a", block=edit(axes=five)), "dnt"))
    assert "VP01" in codes(vp.check(project(tmp_path / "b", block=edit(axes=[])), "dnt"))
    three = [dict(BLOCK["axes"][0], axis=a) for a in ("shot_scale", "lens", "contrast")]
    micro = project(tmp_path / "c", block=edit(axes=three), index={"story_mode": "drama"})
    (micro / "00_brief/GPR.json").write_text(json.dumps({"axes": {"duration_s": {"value": 45}}}), encoding="utf-8")
    assert "VP01" in codes(vp.check(micro, "dnt"))
    long_ = project(tmp_path / "d", block=edit(axes=three), index={"story_mode": "drama"})
    (long_ / "00_brief/GPR.json").write_text(json.dumps({"axes": {"duration_s": {"value": 300}}}), encoding="utf-8")
    assert "VP01" not in codes(vp.check(long_, "dnt"))


@pytest.mark.parametrize("mutate", [
    lambda d: d["axes"][0].update(axis="mood"), lambda d: d["axes"][0].update(start="HUGE"), lambda d: d["axes"][0].update(curve="zigzag"),
    lambda d: d["key_beats"][0]["targets"].update(shot_scale="MEGA"), lambda d: d["contrast_affinity"][0].update(kind="mix"),
])
def test_unknown_axis_value_or_curve_is_vp02(tmp_path, mutate):
    data = edit()
    mutate(data)
    assert "VP02" in codes(vp.check(project(tmp_path, block=data), "dnt"))


def test_break_needs_break_at(tmp_path):
    data = edit()
    del data["axes"][1]["break_at"]
    got = [f for f in vp.check(project(tmp_path, block=data), "dnt") if f["code"] == "VP02"]
    assert got and "break_at" in got[0]["message"]


def test_follows_unknown_beat_or_value_is_vp03(tmp_path):
    data = edit()
    data["axes"][1]["follows"] = "value:없는축"
    data["key_beats"][0]["beat"] = "B09"
    got = [f["target"] for f in vp.check(project(tmp_path, block=data), "dnt") if f["code"] == "VP03"]
    assert len(got) == 2
    assert vp.check(project(tmp_path / "b", block=data, plt=None), "dnt") == []         # no PLT: nothing to cross-check


BOARD_HEADER = "cut,t_start,t_end,beats,shot_size\n"


def rows(sizes: list[str]) -> str:
    out = []
    for i, s in enumerate(sizes, 1):
        out.append(f"S01-C0{i},{(i - 1) * 3},{i * 3},PLT@v1.B0{min(i, 5)},{s}")
    return BOARD_HEADER + "\n".join(out) + "\n"


def only(axis_idx: int = 0, **kw) -> dict:
    data = edit()
    data["axes"] = [dict(data["axes"][axis_idx], **kw)]
    return data


def test_board_trend_opposite_to_rise_is_vp04(tmp_path):
    got = vp.check(project(tmp_path, block=only(), board=rows(["ECU", "CU", "MCU", "MS", "WS"])), "board")
    assert "VP04" in codes(got)


def test_matching_trend_is_clean(tmp_path):
    board = rows(["WS", "MS", "MCU", "CU", "ECU"])
    assert "VP04" not in codes(vp.check(project(tmp_path, block=only(), board=board), "board"))


def test_vp04_skips_when_sizes_unreadable(tmp_path):
    board = "cut,t_start,t_end,beats\n" + "\n".join(f"S01-C0{i},{i},{i + 1},PLT@v1.B0{i}" for i in range(1, 6)) + "\n"
    assert "VP04" not in codes(vp.check(project(tmp_path, block=only(), board=board), "board"))


def test_rhythm_axis_uses_asl(tmp_path):
    board = "cut,t_start,t_end,beats\nS01-C01,0,6,PLT@v1.B01\nS01-C02,6,11,PLT@v1.B02\nS01-C03,11,14,PLT@v1.B03\nS01-C04,14,16,PLT@v1.B04\nS01-C05,16,17,PLT@v1.B05\n"
    faster = {"axis": "rhythm", "follows": "story.intensity", "curve": "rise", "start": "slow", "end": "fast", "reason": "가속"}
    assert "VP04" not in codes(vp.check(project(tmp_path / "a", block=edit(axes=[faster]), board=board), "board"))
    slower = dict(faster, curve="fall")
    assert "VP04" in codes(vp.check(project(tmp_path / "b", block=edit(axes=[slower]), board=board), "board"))


def test_key_beat_target_unmet_is_vp05(tmp_path):
    board = rows(["WS", "MS", "MCU", "CU", "CU"])               # B04 cut is CU, target ECU
    assert "VP05" in codes(vp.check(project(tmp_path, block=only(), board=board), "board"))
    assert "VP05" not in codes(vp.check(project(tmp_path / "b", block=only(), board=rows(["WS", "MS", "MCU", "ECU", "CU"])), "board"))


def test_color_script_without_look_is_vp06(tmp_path):
    data = edit()
    data["color_script"][0]["look"] = ""
    assert "VP06" in codes(vp.check(project(tmp_path, block=data), "p3"))
    assert "VP06" not in codes(vp.check(project(tmp_path / "b"), "p3"))


def test_palette_lock_contradiction_is_vp06(tmp_path):
    wld = "## palette\n\npalette_lock: {main: [200, 230], accent: [210], tolerance_deg: 20}\n"
    data = edit()                                               # color_script says warm
    got = [f for f in vp.check(project(tmp_path, block=data, wld=wld), "p3") if f["code"] == "VP06"]
    assert got and "palette_lock" in got[0]["message"]
    assert not vp.check(project(tmp_path / "b", block=data, wld="palette_lock: {main: [20, 40], accent: [200]}"), "p3")


def test_measured_warmth_trend_is_vp07_info_only(tmp_path):
    root = project(tmp_path, block=only(1, curve="rise", start="cool", end="warm"))
    analysis = tmp_path / "analysis.json"
    analysis.write_text(json.dumps({"thirds": {"t1": {"warm": 0.09}, "t2": {"warm": 0.03}, "t3": {"warm": -0.02}}}), encoding="utf-8")
    got = vp.check(root, "anim", analysis=analysis)
    assert [(f["code"], f["severity"]) for f in got] == [("VP07", "info")]
    analysis.write_text(json.dumps({"thirds": {"t1": {"warm": -0.02}, "t2": {"warm": 0.03}, "t3": {"warm": 0.09}}}), encoding="utf-8")
    assert vp.check(root, "anim", analysis=analysis) == []
    assert vp.check(root, "anim") == []                         # no analysis file: nothing to compare


def test_templates_carry_the_blocks():
    dnt = (PRE / "production-director/assets/DNT-template.md").read_text(encoding="utf-8")
    data, err = vp.parse_block(dnt)
    assert err is None and data["visual_contract"] == 1 and data["axes"]
    wld = (PRE / "world-designer/assets/WLD-template.md").read_text(encoding="utf-8")
    assert "## look" in wld and "palette_lock" in wld


def test_cli_exit_codes(tmp_path):
    root = project(tmp_path, block=edit(axes=[]))
    proc = subprocess.run([sys.executable, str(PRE / "scripts/visual_progression_check.py"), "--project", str(root), "--json"], capture_output=True, text=True)
    assert proc.returncode == 0 and json.loads(proc.stdout)["findings"][0]["code"] == "VP01"
    strict = subprocess.run([sys.executable, str(PRE / "scripts/visual_progression_check.py"), "--project", str(root), "--strict", "--json"], capture_output=True, text=True)
    assert strict.returncode == 1 and json.loads(strict.stdout)["findings"][0]["severity"] == "error"
    bad = subprocess.run([sys.executable, str(PRE / "scripts/visual_progression_check.py"), "--project", str(tmp_path / "x")], capture_output=True, text=True)
    assert bad.returncode == 2
