"""DES-70 §3.6: story_lint SL00-SL12 (warning mode)."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

PRE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PRE / "scripts"))

import story_lint as sl  # noqa: E402

CORE = {
    "story_contract": 2,
    "logline": "막내가 회의록 한 장으로 공을 가로채는 팀장의 판을 뒤집는다",
    "logline_check": {"irony": "가장 약한 사람의 종이 한 장", "picture": "회의실에서 내미는 회의록", "audience": "직장인"},
    "controlling_idea": {"value": "정의", "charge": "+", "cause": "증거를 스스로 내밀 때"},
    "protagonist": {"id": "CHR-01", "want": "공을 되찾는다", "need": "스스로를 믿기", "flaw": "참기만 한다", "decision_rule": "증거가 없으면 말하지 않는다"},
    "opposition": {"kind": "person", "ref": "CHR-02", "wants_same": "같은 성과를 원한다", "on_screen": "회의실의 팀장"},
    "stakes": {"STK": "팀에서의 자리", "visible_as": "CHR-01의 빈 책상"},
    "ending": {"type": "up", "value_shift": "정의: - → +"},
    "bookends": {"opening_image": "넘겨지는 보고서", "final_image": "빈 회의실의 막내", "relation": "opposite"},
}

PLT = """# PLT
## B01
function: hook
scene: S01
t: 0-4
## B02
function: escalation
scene: S01
t: 12-30
value: 신뢰 + → ±
conflict: CHR-01 >< CHR-02 (보고서)
link: therefore
## B03
function: turn
scene: S02
t: 30-40
value: 신뢰 ± → -
conflict: CHR-01 >< CHR-02 (회의록)
turn: action — 회의록을 꺼낸다
link: but
## B04
function: crisis
scene: S02
t: 40-48
value: 정의 - → ±
conflict: CHR-01 >< CHR-02 (자리)
choice: 막내가 외톨이가 될 줄 알고 회의록을 내민다
link: therefore
## B05
function: climax
scene: S03
t: 48-54
value: 정의 ± → +
conflict: CHR-01 >< CHR-02 (결판)
choice: 이름을 걸고 읽는다
link: therefore
setup_payoff: pays SP-01
## B06
function: button
scene: S03
t: 54-58
## setups
| SP | 종류 | 심는 비트 | 회수 비트 | 회수 방식 | thr |
|---|---|---|---|---|---|
| SP-01 | prop | B01 | B05 | 회의록 | |
"""

SCR = """# SCR
## S01
목표: 공을 지킨다
장애: 팀장이 보고서를 가져간다
전환: B02 (신뢰 + → ±)
- D001: 제 보고서인데요.
## S02
목표: 증거를 낸다
장애: 침묵하는 분위기
전환: B03 (신뢰 ± → -)
- D002: 회의록입니다.
## S03
목표: 끝까지 읽는다
장애: 팀장의 압박
전환: B05 (정의 ± → +)
- D003: 읽겠습니다.
"""


def syn_text(core: dict | None) -> str:
    return "# SYN\n\n## 로그라인\nx\n\n## story_core\n\n```json\n" + json.dumps(core, ensure_ascii=False, indent=1) + "\n```\n"


def make_project(tmp: Path, core: dict | None = None, plt: str = PLT, scr: str = SCR, duration: float | None = 58,
                 index: dict | None = None, extra: dict[str, str] | None = None, raw_syn: str | None = None) -> Path:
    (tmp / "01_story").mkdir(parents=True, exist_ok=True)
    (tmp / "00_brief").mkdir(exist_ok=True)
    (tmp / "01_story/SYN.md").write_text(raw_syn if raw_syn is not None else syn_text(core), encoding="utf-8")
    (tmp / "01_story/PLT.md").write_text(plt, encoding="utf-8")
    (tmp / "01_story/SCR.md").write_text(scr, encoding="utf-8")
    (tmp / "00_brief/index.json").write_text(json.dumps(index if index is not None else {"story_mode": "drama", "serial": False}), encoding="utf-8")
    if duration is not None:
        (tmp / "00_brief/GPR.json").write_text(json.dumps({"axes": {"duration_s": {"value": duration}}}), encoding="utf-8")
    for rel, text in (extra or {}).items():
        path = tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp


def clean(tmp: Path, **kw) -> Path:
    return make_project(tmp, core=copy.deepcopy(CORE), **kw)


def codes(result: dict) -> list[str]:
    return [f["code"] for f in result["findings"]]


def test_clean_micro_has_no_warnings(tmp_path):
    result = sl.lint(clean(tmp_path))
    assert codes(result) == [], result["findings"]
    assert result["schema"] == "story-lint-v1" and result["length_tier"] == "micro" and result["contract"] == 2


def test_legacy_without_contract_is_info_only(tmp_path):
    root = make_project(tmp_path, raw_syn="## 로그라인\nx\n", plt="## B01\nscene: S01\n", scr="## S01\n- D001: a\n")
    result = sl.lint(root)
    assert [(f["code"], f["severity"]) for f in result["findings"]] == [("SL00", "info")]
    assert result["contract"] is None


def test_core_with_wrong_contract_version_is_legacy(tmp_path):
    core = copy.deepcopy(CORE)
    core["story_contract"] = 1
    assert [f["code"] for f in sl.lint(make_project(tmp_path, core=core))["findings"]] == ["SL00"]


def test_malformed_story_core_is_sl01(tmp_path):
    result = sl.lint(make_project(tmp_path, raw_syn="## story_core\n```json\n{bad\n```\n"))
    assert codes(result) == ["SL01"] and "story_core JSON" in result["findings"][0]["message"]


def test_missing_required_field_is_sl01(tmp_path):
    core = copy.deepcopy(CORE)
    del core["opposition"]["on_screen"]
    findings = sl.lint(make_project(tmp_path, core=core))["findings"]
    assert [(f["code"], f["target"]) for f in findings] == [("SL01", "story_core.opposition.on_screen")]


def test_unfilled_template_placeholder_counts_as_missing(tmp_path):
    core = copy.deepcopy(CORE)
    core["protagonist"]["want"] = "<화면에서 보이는 목표>"
    assert [f["target"] for f in sl.lint(make_project(tmp_path, core=core))["findings"]] == ["story_core.protagonist.want"]


@pytest.mark.parametrize("visible,flagged", [("명예", True), ("행복", True), ("꿈", True), ("CHR-02의 가게", False), ("빈 책상", False)])
def test_visible_as_abstract_word_is_sl01(tmp_path, visible, flagged):
    core = copy.deepcopy(CORE)
    core["stakes"]["visible_as"] = visible
    got = [f for f in sl.lint(make_project(tmp_path, core=core))["findings"] if f["code"] == "SL01"]
    assert bool(got) is flagged
    if flagged:
        assert got[0]["target"] == "story_core.stakes.visible_as"


def test_short_tier_requires_controlling_idea_and_bookends(tmp_path):
    core = copy.deepcopy(CORE)
    del core["controlling_idea"], core["bookends"]
    root = make_project(tmp_path, core=core, duration=120)
    got = {f["target"] for f in sl.lint(root)["findings"] if f["code"] == "SL01"}
    assert got == {"story_core.controlling_idea", "story_core.bookends"}


def test_mid_tier_requires_need_flaw_rule(tmp_path):
    core = copy.deepcopy(CORE)
    for key in ("need", "flaw", "decision_rule"):
        del core["protagonist"][key]
    del core["opposition"]["wants_same"]
    got = {f["target"] for f in sl.lint(make_project(tmp_path, core=core, duration=300))["findings"] if f["code"] == "SL01"}
    assert got == {"story_core.protagonist.need", "story_core.protagonist.flaw", "story_core.protagonist.decision_rule",
                   "story_core.opposition.wants_same"}


def test_controlling_idea_empty_value_is_sl02(tmp_path):
    core = copy.deepcopy(CORE)
    core["controlling_idea"]["cause"] = ""
    got = sl.lint(make_project(tmp_path, core=core))["findings"]
    assert [f["code"] for f in got] == ["SL02"]


def test_length_tier_override_needs_reason(tmp_path):
    core = copy.deepcopy(CORE)
    core["length_tier"] = "mid"
    assert any(f["code"] == "SL01" and "length_tier_reason" in f["message"] for f in sl.lint(make_project(tmp_path, core=core))["findings"])
    core["length_tier_reason"] = "원작 분량"
    assert sl.lint(make_project(tmp_path / "b", core=core))["length_tier"] == "mid"


def test_value_unchanged_is_sl03_and_hook_exempt(tmp_path):
    plt = PLT.replace("value: 신뢰 ± → -", "value: 신뢰 ± → ±")
    result = sl.lint(clean(tmp_path, plt=plt))
    assert [(f["code"], f["target"]) for f in result["findings"] if f["code"] == "SL03"] == [("SL03", "B03")]
    assert "B01" not in [f["target"] for f in result["findings"]]


def test_missing_value_is_sl03(tmp_path):
    plt = PLT.replace("value: 정의 - → ±\n", "")
    assert ("SL03", "B04") in [(f["code"], f["target"]) for f in sl.lint(clean(tmp_path, plt=plt))["findings"]]


def test_missing_conflict_is_sl04(tmp_path):
    plt = PLT.replace("conflict: CHR-01 >< CHR-02 (회의록)\n", "")
    assert [(f["code"], f["target"]) for f in sl.lint(clean(tmp_path, plt=plt))["findings"]] == [("SL04", "B03")]


def test_two_and_then_links_is_sl05(tmp_path):
    plt = PLT.replace("link: but", "link: and_then").replace("link: therefore\n## B03", "link: and_then\n## B03")
    got = [f for f in sl.lint(clean(tmp_path, plt=plt))["findings"] if f["code"] == "SL05"]
    assert len(got) == 1 and got[0]["target"] == "B03"


def test_single_and_then_is_fine(tmp_path):
    plt = PLT.replace("link: but", "link: and_then")
    assert "SL05" not in codes(sl.lint(clean(tmp_path, plt=plt)))


def test_setup_without_payoff_is_sl06(tmp_path):
    plt = PLT.replace("| SP-01 | prop | B01 | B05 | 회의록 | |", "| SP-01 | prop | B01 | | 회의록 | |").replace("setup_payoff: pays SP-01\n", "")
    assert ("SL06", "SP-01") in [(f["code"], f["target"]) for f in sl.lint(clean(tmp_path, plt=plt))["findings"]]


def test_payoff_before_setup_is_sl06(tmp_path):
    plt = PLT.replace("| SP-01 | prop | B01 | B05 |", "| SP-01 | prop | B05 | B01 |")
    assert "SL06" in codes(sl.lint(clean(tmp_path, plt=plt)))


def test_payoff_ref_without_plant_is_sl06(tmp_path):
    plt = PLT.split("## setups")[0]
    assert "SL06" in codes(sl.lint(clean(tmp_path, plt=plt)))


def test_thr_present_defers_sl06_and_reports_unregistered(tmp_path):
    plt = PLT.replace("| SP-01 | prop | B01 | B05 | 회의록 | |", "| SP-01 | prop | B01 | | 회의록 | |").replace("setup_payoff: pays SP-01\n", "")
    result = sl.lint(clean(tmp_path, plt=plt, extra={"02_bible/THR.md": "# THR\n"}))
    assert "SL06" not in [f["code"] for f in result["findings"] if f["severity"] != "info"]
    assert any(f["code"] == "SL06" and f["severity"] == "info" and "THR" in f["message"] for f in result["findings"])


def test_climax_without_choice_is_sl07_except_ad(tmp_path):
    plt = PLT.replace("choice: 이름을 걸고 읽는다\n", "")
    assert [(f["code"], f["target"]) for f in sl.lint(clean(tmp_path, plt=plt))["findings"]] == [("SL07", "B05")]
    ad = sl.lint(clean(tmp_path / "ad", plt=plt, index={"story_mode": "ad", "serial": False}))
    assert "SL07" not in codes(ad)


def test_no_net_value_change_is_sl08(tmp_path):
    plt = PLT.replace("value: 정의 - → ±", "value: 신뢰 - → +").replace("value: 정의 ± → +", "value: 신뢰 + → +")
    plt = plt.replace("value: 신뢰 + → ±", "value: 신뢰 + → -").replace("value: 신뢰 ± → -", "value: 신뢰 - → +")
    assert "SL08" in codes(sl.lint(clean(tmp_path, plt=plt)))


def test_open_ending_with_reason_downgrades_sl08(tmp_path):
    core = copy.deepcopy(CORE)
    core["ending"] = {"type": "open", "open_reason": "다음 화로 이어진다"}
    plt = PLT.replace("value: 정의 - → ±", "value: 신뢰 - → +").replace("value: 정의 ± → +", "value: 신뢰 + → +")
    plt = plt.replace("value: 신뢰 + → ±", "value: 신뢰 + → -").replace("value: 신뢰 ± → -", "value: 신뢰 - → +")
    got = [f for f in sl.lint(make_project(tmp_path, core=core, plt=plt))["findings"] if f["code"] == "SL08"]
    assert got and got[0]["severity"] == "info"


def test_duplicate_beat_id_warns(tmp_path):
    plt = PLT + "## B03\nfunction: button\n"
    got = [f for f in sl.lint(clean(tmp_path, plt=plt))["findings"] if f["code"] == "SL09"]
    assert [f["target"] for f in got] == ["B03"]


def test_unknown_or_missing_function_is_sl09(tmp_path):
    plt = PLT.replace("function: turn", "function: twist").replace("function: button", "scene: S03")
    targets = sorted(f["target"] for f in sl.lint(clean(tmp_path, plt=plt))["findings"] if f["code"] == "SL09")
    assert targets == ["B03", "B06"]


def test_function_window_mismatch_is_sl09(tmp_path):
    plt = PLT.replace("function: turn\nscene: S02", "function: turn\nwindow: setup\nscene: S02")
    assert ("SL09", "B03") in [(f["code"], f["target"]) for f in sl.lint(clean(tmp_path, plt=plt))["findings"]]


def test_scene_without_head_is_sl10(tmp_path):
    scr = SCR.replace("장애: 침묵하는 분위기\n", "")
    got = [f for f in sl.lint(clean(tmp_path, scr=scr))["findings"] if f["code"] == "SL10"]
    assert [f["target"] for f in got] == ["S02"] and "장애" in got[0]["message"]


def test_scene_turn_pointing_to_unknown_beat_is_sl10(tmp_path):
    scr = SCR.replace("전환: B03", "전환: B09")
    assert ("SL10", "S02") in [(f["code"], f["target"]) for f in sl.lint(clean(tmp_path, scr=scr))["findings"]]


def test_bookends_missing_is_sl11_info_on_micro(tmp_path):
    core = copy.deepcopy(CORE)
    del core["bookends"]
    got = sl.lint(make_project(tmp_path, core=core))["findings"]
    assert [(f["code"], f["severity"]) for f in got] == [("SL11", "info")]


def test_beat_outside_tier_window_is_sl12_info(tmp_path):
    plt = PLT.replace("function: hook\nscene: S01\nt: 0-4", "function: hook\nscene: S01\nt: 30-34")
    got = [f for f in sl.lint(clean(tmp_path, plt=plt))["findings"] if f["code"] == "SL12"]
    assert [(f["target"], f["severity"]) for f in got] == [("B01", "info")]


def test_unknown_length_uses_micro_minimum(tmp_path):
    result = sl.lint(clean(tmp_path, duration=None))
    assert result["length_tier"] == "micro"
    assert [f["code"] for f in result["findings"]] == ["SL00"] and "tier" in result["findings"][0]["message"]


def test_missing_index_assumes_drama_with_info(tmp_path):
    root = clean(tmp_path)
    (root / "00_brief/index.json").unlink()
    result = sl.lint(root)
    assert result["story_mode"] == "drama" and [f["code"] for f in result["findings"]] == ["SL00"]


def test_argument_mode_skips_conflict_and_choice_and_trims_required(tmp_path):
    core = {"story_contract": 2, "logline": "통념과 달리 증거는 목소리보다 크다", "controlling_idea": {"value": "증거", "charge": "+", "cause": "기록이 남을 때"}}
    plt = "## B01\nfunction: hook\nscene: S01\n## B02\nfunction: crisis\nscene: S01\nvalue: 통념 + → -\n## B03\nfunction: button\nscene: S01\n"
    result = sl.lint(make_project(tmp_path, core=core, plt=plt, scr="## S01\n목표: a\n장애: b\n전환: B02\n", index={"story_mode": "argument", "serial": False}))
    assert result["findings"] == [], result["findings"]


def test_json_reports_lenses(tmp_path):
    result = sl.lint(clean(tmp_path))
    assert "semantic judgement (QA1 lane D)" in result["lenses_not_checked"]
    assert any("QA-LOGIC" in x for x in result["lenses_not_checked"])
    assert result["lenses_checked"] and result["summary_line"].startswith("구조 점검:")


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(PRE / "scripts/story_lint.py"), *args], capture_output=True, text=True)


def test_cli_default_exit_zero_even_with_findings(tmp_path):
    root = clean(tmp_path, plt=PLT.replace("value: 신뢰 ± → -", "value: 신뢰 ± → ±"))
    proc = run_cli("--project", str(root), "--json")
    assert proc.returncode == 0 and "SL03" in proc.stdout


def test_strict_promotes_only_sl01_sl03_sl09(tmp_path):
    root = clean(tmp_path, plt=PLT.replace("value: 신뢰 ± → -", "value: 신뢰 ± → ±"))
    assert run_cli("--project", str(root), "--strict").returncode == 1
    only_sl05 = clean(tmp_path / "b", plt=PLT.replace("link: but", "link: and_then").replace("link: therefore\n## B03", "link: and_then\n## B03"))
    proc = run_cli("--project", str(only_sl05), "--strict", "--json")
    assert proc.returncode == 0
    sev = {f["code"]: f["severity"] for f in json.loads(proc.stdout)["findings"]}
    assert sev["SL05"] == "warning"


def test_cli_unreadable_project_exits_2(tmp_path):
    assert run_cli("--project", str(tmp_path / "nope")).returncode == 2


# ---- DES-69 integration: story-logic.json is the thread ledger
LEDGER_T1 = json.dumps({"schema": "story-logic-v1", "threads": [{"id": "T1", "kind": "promise", "text": "회의록"}]}, ensure_ascii=False)
UNPAIRED = PLT.replace("| SP-01 | prop | B01 | B05 | 회의록 | |", "| SP-01 | prop | B01 | | 회의록 | |").replace("setup_payoff: pays SP-01\n", "")


def sl06(result: dict) -> list[dict]:
    return [f for f in result["findings"] if f["code"] == "SL06"]


def test_story_logic_ledger_counts_as_thread_ledger(tmp_path):
    result = sl.lint(clean(tmp_path, plt=UNPAIRED, extra={"story-logic.json": LEDGER_T1}))
    assert all(f["severity"] == "info" for f in sl06(result)) and sl06(result)
    assert sl.thr_ids(tmp_path) == {"T1"} and sl.thr_present(tmp_path)


def test_thr_column_pointing_to_unknown_thread_is_info(tmp_path):
    plt = PLT.replace("| SP-01 | prop | B01 | B05 | 회의록 | |", "| SP-01 | prop | B01 | B05 | 회의록 | T9 |")
    got = sl06(sl.lint(clean(tmp_path, plt=plt, extra={"story-logic.json": LEDGER_T1})))
    assert [(f["severity"], "T9" in f["message"]) for f in got] == [("info", True)]


def test_thr_column_matching_ledger_has_no_finding(tmp_path):
    plt = PLT.replace("| SP-01 | prop | B01 | B05 | 회의록 | |", "| SP-01 | prop | B01 | B05 | 회의록 | T1 |")
    assert sl06(sl.lint(clean(tmp_path, plt=plt, extra={"story-logic.json": LEDGER_T1}))) == []


def test_corrupt_ledger_does_not_crash_lint(tmp_path):
    result = sl.lint(clean(tmp_path, plt=UNPAIRED, extra={"story-logic.json": "{bad"}))
    assert sl.thr_ids(tmp_path) is None
    assert [f["severity"] for f in sl06(result)] == ["warning"]           # falls back to the plain SL06 rule


@pytest.mark.parametrize("body", ['{"threads": "T1"}', '{"threads": []}', '[]', '{"other": 1}'])
def test_ledger_without_usable_threads_is_not_a_thread_ledger(tmp_path, body):
    clean(tmp_path, extra={"story-logic.json": body})
    assert sl.thr_ids(tmp_path) is None


def test_story_lint_does_not_report_story_logic_defects(tmp_path):
    import shutil
    fixture = PRE / "tests/fixtures/story_logic/defect"
    root = clean(tmp_path)
    shutil.copy(fixture / "story-logic.json", root / "story-logic.json")
    shutil.copytree(fixture / "scripts", root / "scripts")
    result = sl.lint(root)
    assert all(f["code"].startswith("SL") for f in result["findings"])
    banned = ("규칙 변경", "타임라인", "비선형", "world_rules", "LG0", "LG1")
    assert not [f for f in result["findings"] if any(b in f["message"] for b in banned)]
    assert any("QA-LOGIC" in x for x in result["lenses_not_checked"])
