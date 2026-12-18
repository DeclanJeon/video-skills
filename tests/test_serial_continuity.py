"""Review round 12: series continuity (DES-17 §9), warning mode throughout."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRE_SCRIPTS = ROOT / "video-preproduction-skills" / "scripts"
for _p in (ROOT / "scripts", PRE_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import serial_continuity as sc  # noqa: E402
import series_bible as sb  # noqa: E402
import serial_lint  # noqa: E402


def kinds(report):
    return {f["kind"] for f in report["findings"]}


def write_project(tmp_path, *, gpr=None, index=None, bible=None):
    brief = tmp_path / "00_brief"
    brief.mkdir(parents=True, exist_ok=True)
    if gpr is not None:
        (brief / "GPR.json").write_text(json.dumps(gpr), encoding="utf-8")
    if index is not None:
        (brief / "index.json").write_text(json.dumps(index), encoding="utf-8")
    if bible is not None:
        (tmp_path / "series-bible.json").write_text(json.dumps(bible, ensure_ascii=False),
                                                   encoding="utf-8")
    return tmp_path


SERIAL_GPR = {"axes": {"episode_structure": {"values": ["serial_episode"]}}, "overlays": ["O-SERIAL"]}


def good_bible():
    return {
        "series": "버림받은 약혼녀", "final_episode": "EP02",
        "engine": {"recurring_conflict": "매 회 집안의 숨은 장부 한 장이 새 갈등을 연다", "why_it_renews": "장부는 매 회 다른 인물의 것이다",
                   "pilot_type": "premise", "pilot_promise": "매 회 장부 한 장이 한 사람의 거짓을 드러낸다"},
        "entities": [{"id": "CHR-01", "name": "서윤"}, {"id": "CHR-02", "name": "집사"},
                     "PRP-01", "LOC-01"],
        "fixed_terms": {"회계장부": ["장부책"]},
        "forbidden_changes": [{"entity": "CHR-01", "forbidden_state": "dead"}],
        "open_questions": [{"id": "EPQ-01", "opened_ep": "EP01", "answered_ep": "EP02"}],
        "foreshadow": [{"id": "FS-01", "planted_ep": "EP01", "payoff_ep": "EP02", "status": "paid"}],
        "episodes": [
            {"id": "EP01", "events": ["열쇠를 받는다"], "hook_type": "H1", "cliffhanger": "문이 열린다",
             "state_delta": {
                 "possession": [{"entity": "PRP-01", "holder": "CHR-01"}],
                 "knowledge": [{"entity": "audience", "fact": "ledger_swapped",
                                "audience_only": True, "keywords": ["장부"]}],
                 "appearance": [{"entity": "CHR-01", "state": "WRD-01"}],
                 "relationship": [{"entity": "CHR-01", "with": "CHR-02", "state": "distrust"}],
                 "location_state": [{"entity": "LOC-01", "state": "intact"}],
                 "memo": "자유 메모"}},
            {"id": "EP02", "events": ["진실을 안다"], "hook_type": "H5", "cliffhanger": "끝",
             "state_start": {"possession": [{"entity": "PRP-01", "holder": "CHR-01"}]},
             "state_delta": {"knowledge": [{"entity": "CHR-01", "fact": "ledger_swapped"}]}},
        ],
    }


# ---- 1. serial verdict derivation / pin / override
def test_serial_derived_from_episode_structure_without_manual_flag():
    verdict = sc.derive_serial({}, SERIAL_GPR)
    assert verdict["serial"] is True and verdict["source"] == "episode_structure"
    assert sc.derive_serial({}, {"axes": {"episode_structure": {"values": ["compilation"]}}})["compilation"]
    assert sc.derive_serial({}, {"overlays": ["O-SERIAL"]})["serial"] is True
    assert sc.derive_serial({}, {})["serial"] is False  # single/anthology unchecked


def test_pin_serial_writes_basis_and_preserves_index(tmp_path):
    write_project(tmp_path, gpr=SERIAL_GPR, index={"ready": True, "route": "R-LIVE"})
    verdict = sb.pin_serial(tmp_path)
    idx = json.loads((tmp_path / "00_brief/index.json").read_text(encoding="utf-8"))
    assert verdict["serial"] is True
    assert idx["serial"] is True and idx["ready"] is True
    assert idx["serial_basis"]["source"] == "episode_structure"
    assert "serial_episode" in idx["serial_basis"]["basis"]


def test_override_needs_reason(tmp_path):
    write_project(tmp_path, gpr=SERIAL_GPR, index={})
    try:
        sb.pin_serial(tmp_path, override=False)
        raise AssertionError("override without reason must raise")
    except ValueError:
        pass
    verdict = sb.pin_serial(tmp_path, override=False, reason="단발 스페셜로 재편")
    assert verdict["serial"] is False and verdict["source"] == "manual_override"
    # a reason-less override already sitting in the index is ignored + warned
    verdict = sc.derive_serial({"serial_override": {"serial": False}}, SERIAL_GPR)
    assert verdict["serial"] is True
    assert verdict["warnings"][0]["kind"] == "serial_override_no_reason"


def test_serial_without_bible_warns_not_blocks(tmp_path):
    write_project(tmp_path, gpr=SERIAL_GPR)
    report = sb.check_series_bible(tmp_path)
    assert "series_bible_missing" in kinds(report)
    assert sb.lint_series_bible(tmp_path) == []  # warning mode: no errors
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/series_bible.py"), str(tmp_path)],
                          capture_output=True, text=True)
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["warnings"]


def test_single_project_without_bible_is_unchecked(tmp_path):
    report = sb.check_series_bible(tmp_path)
    assert report["findings"] == [] and report["serial"]["serial"] is False


# ---- 2. bible schema: entities, axes, forbidden, legacy
def test_good_bible_is_clean(tmp_path):
    write_project(tmp_path, gpr=SERIAL_GPR, bible=good_bible())
    report = sb.check_series_bible(tmp_path)
    assert report["findings"] == [], report["findings"]
    assert report["badges"]["open_epq"] == 0 and report["badges"]["unpaid_foreshadow"] == []


def test_forbidden_state_and_unregistered_entity_are_caught():
    bible = good_bible()
    bible["episodes"][0]["state_delta"]["appearance"] = [{"entity": "CHR-01", "state": "dead"}]
    bible["episodes"][1]["state_delta"]["possession"] = [{"entity": "PRP-99", "holder": "CHR-02"}]
    report = sc.analyze_bible(bible, serial=True)
    assert "forbidden_state_reached" in kinds(report)
    assert "entity_unregistered" in kinds(report)  # PRP-99 never declared


def test_legacy_freeform_reads_as_warning():
    bible = {"series": "s", "forbidden_changes": ["hero dies"],
             "episodes": [{"id": "e1", "events": ["x"]},
                          {"id": "e2", "events": ["y"], "state_changes": {"hero": "injured"}}]}
    report = sc.analyze_bible(bible, serial=True)
    assert {"forbidden_legacy_freeform", "state_legacy_freeform"} <= kinds(report)
    assert all(f["severity"] == "warning" for f in report["findings"])


def test_unknown_axis_warns_memo_allowed():
    bible = good_bible()
    bible["episodes"][0]["state_delta"]["mood"] = [{"entity": "CHR-01", "state": "sad"}]
    assert "state_axis_unknown" in kinds(sc.analyze_bible(bible, serial=True))


# ---- 3. EPQ / foreshadow ledgers
def test_epq_answered_without_new_and_final_leftovers():
    bible = good_bible()
    bible["episodes"].append({"id": "EP03", "events": ["z"]})
    bible["final_episode"] = "EP03"
    bible["open_questions"].append({"id": "EPQ-02", "opened_ep": "EP02", "answered_ep": None})
    bible["foreshadow"].append({"id": "FS-02", "planted_ep": "EP02", "payoff_ep": None,
                                "status": "planted"})
    found = kinds(sc.analyze_bible(bible, serial=True))
    # EPQ-01 answered in EP02 and EPQ-02 opens there -> no missing-new warning;
    # but EPQ-02/FS-02 are left over at the final episode.
    assert "epq_answered_without_new" not in found
    assert {"epq_unanswered_at_final", "foreshadow_unpaid_at_final"} <= found
    bible["open_questions"] = [{"id": "EPQ-01", "opened_ep": "EP01", "answered_ep": "EP02"}]
    assert "epq_answered_without_new" in kinds(sc.analyze_bible(bible, serial=True))
    # season carry-over declaration resolves the final-episode warnings
    bible["season_carryover"] = ["EPQ-02", "FS-02"]
    bible["open_questions"].append({"id": "EPQ-02", "opened_ep": "EP02", "answered_ep": None})
    found = kinds(sc.analyze_bible(bible, serial=True))
    assert "epq_unanswered_at_final" not in found and "foreshadow_unpaid_at_final" not in found


def test_foreshadow_payoff_without_plant():
    bible = good_bible()
    bible["foreshadow"] = [{"id": "FS-09", "planted_ep": None, "payoff_ep": "EP02", "status": "paid"}]
    assert "foreshadow_payoff_without_plant" in kinds(sc.analyze_bible(bible, serial=True))


def test_board_open_question_not_in_ledger():
    bible = good_bible()
    bible["open_questions"] = []
    report = sc.analyze_bible(bible, serial=True,
                              board_episodes=[{"id": "EP01", "open_question": "누가 바꿨나"}])
    assert "epq_board_not_in_ledger" in kinds(report)


# ---- 4. episode boundary comparison
def test_boundary_reversal_warns_event_basis_passes():
    bible = good_bible()
    bible["episodes"][1]["state_start"] = {"possession": [{"entity": "PRP-01", "holder": "CHR-02"}]}
    assert "boundary_reversal" in kinds(sc.analyze_bible(bible, serial=True))
    bible["episodes"][1]["state_start"]["possession"][0]["event"] = "밤사이 집사가 열쇠를 훔쳤다"
    assert "boundary_reversal" not in kinds(sc.analyze_bible(bible, serial=True))


def test_delta_flip_flop_without_event_warns():
    bible = good_bible()
    bible["episodes"][1]["state_delta"]["location_state"] = [{"entity": "LOC-01", "state": "burned"}]
    bible["episodes"].append({"id": "EP03", "events": [],
                              "state_delta": {"location_state": [{"entity": "LOC-01", "state": "intact"}]}})
    assert "boundary_reversal" in kinds(sc.analyze_bible(bible, serial=True))
    bible["episodes"][2]["state_delta"]["location_state"][0]["event"] = "복원 공사 완료"
    assert "boundary_reversal" not in kinds(sc.analyze_bible(bible, serial=True))


# ---- 5. knowledge asymmetry review queue (never a block)
def test_audience_only_fact_asserted_by_character_is_review_candidate():
    bible = good_bible()
    bible["episodes"][0]["dialogue"] = [{"speaker": "서윤", "text": "장부가 바뀐 거 다 알아요"}]
    report = sc.analyze_bible(bible, serial=True)
    assert len(report["review_queue"]) == 1
    item = report["review_queue"][0]
    assert item["speaker"] == "CHR-01" and item["severity"] == "review"
    assert not any(f["kind"].startswith("knowledge") for f in report["findings"])
    # once the character legitimately learns it (EP02 delta), no candidate
    bible["episodes"][0]["dialogue"] = []
    bible["episodes"][1]["dialogue"] = [{"speaker": "CHR-01", "text": "장부가 바뀌었군요"}]
    assert sc.analyze_bible(bible, serial=True)["review_queue"] == []


def test_fixed_term_candidate_from_text():
    bible = good_bible()
    bible["episodes"][0]["captions"] = ["장부책을 펼친다"]
    assert "fixed_term_candidate" in kinds(sc.analyze_bible(bible, serial=True))


# ---- 6. compilation / season / recap badges + check_bible narrowing
def test_compilation_badges_and_recap_computation():
    bible = good_bible()
    bible["episodes"][1]["hook_type"] = "H1"           # duplicate hook in the merge
    bible["episodes"][1]["cliffhanger"] = "문이 열린다"  # duplicate cliffhanger
    bible["open_questions"] = [{"id": "EPQ-01", "opened_ep": "EP01", "answered_ep": None}]
    bible["final_episode"] = None
    report = sc.analyze_bible(bible, serial=True, compilation=True)
    assert {"compilation_duplicate_hook", "compilation_duplicate_cliffhanger"} <= kinds(report)
    assert report["badges"]["recap_points"] == ["EP02"]  # unanswered EPQ + compilation


def test_recap_required_declared_vs_computed():
    bible = good_bible()
    bible["open_questions"] = [{"id": "EPQ-01", "opened_ep": "EP01", "answered_ep": None}]
    bible["final_episode"] = None
    bible["episodes"][1].update(gap_days=14, recap_required=False)
    report = sc.analyze_bible(bible, serial=True)
    assert "recap_required_mismatch" in kinds(report)
    assert report["badges"]["recap_points"] == ["EP02"]
    bible["episodes"][1].update(gap_days=1, recap_required=False)
    assert "recap_required_mismatch" not in kinds(sc.analyze_bible(bible, serial=True))


def test_season_boundary_needs_carryover_declaration():
    bible = good_bible()
    bible["final_episode"] = None
    bible["open_questions"] = [{"id": "EPQ-01", "opened_ep": "EP01", "answered_ep": None}]
    bible["episodes"][0]["season"] = 1
    bible["episodes"][1]["season"] = 2
    report = sc.analyze_bible(bible, serial=True)
    assert "season_carryover_undeclared" in kinds(report)
    assert report["badges"]["season_boundaries"] == ["EP02"]
    bible["season_carryover"] = ["EPQ-01"]
    assert "season_carryover_undeclared" not in kinds(sc.analyze_bible(bible, serial=True))


def test_check_bible_requires_field_form_not_word_mention(tmp_path):
    bible_dir = tmp_path / "02_bible"
    bible_dir.mkdir()
    (bible_dir / "SYN-01.md").write_text(
        "<!-- STK: 주석 속 언급 -->\n```\nantagonist: 코드블록\nEPQ-01: 코드블록\n```\n"
        "STK라는 단어를 본문에 적었다.\n", encoding="utf-8")
    findings = serial_lint.check_bible(bible_dir)
    assert len(findings) == 3  # comment/code/word mentions do not pass
    (bible_dir / "SYN-01.md").write_text(
        "## STK\n가게를 잃을 수 있다\n- antagonist: 임대료\nEPQ-01: 누가 장부를 바꿨나\n",
        encoding="utf-8")
    assert serial_lint.check_bible(bible_dir) == []


def test_serial_lint_missing_bible_is_warning_exit_zero(tmp_path):
    board = tmp_path / "04_board"
    board.mkdir()
    with (board / "index.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["episode", "cut", "hook_type", "new_info",
                                                    "open_question", "state_in", "state_out",
                                                    "caption"])
        writer.writeheader()
        writer.writerow({"episode": "EP01", "cut": "C01", "hook_type": "H1",
                         "new_info": "봉투", "open_question": "누가", "state_in": "a",
                         "state_out": "b", "caption": "문이 열린다"})
    proc = subprocess.run([sys.executable, str(PRE_SCRIPTS / "serial_lint.py"),
                           "--project", str(board), "--json"],
                          capture_output=True, text=True)
    payload = json.loads(proc.stdout)
    assert proc.returncode == 0 and payload["ok"] is True
    assert payload["warnings"] == 1
    assert payload["badges"]["end_state_candidates"] == {"EP01": "b"}


def test_draft_bible_from_board_rows():
    rows = [{"episode": "EP01", "hook_type": "H1", "open_question": "누가", "state_out": "b"},
            {"episode": "EP02", "hook_type": "H2", "open_question": "", "state_out": "c"}]
    draft = sc.draft_bible_from_board(rows, series="s")
    assert [e["id"] for e in draft["episodes"]] == ["EP01", "EP02"]
    assert draft["episodes"][0]["_end_state_candidate"] == "b"


def test_genre_dir_build_pins_serial_verdict(tmp_path):
    import genre_dir as gd
    import genre_profile as gp

    gpr = gp.build("서윤 드라마 6화 시리즈로 만들어줘")
    gpr.update(gp.decide(gpr))
    idx = gd.build(gpr, tmp_path / "00_brief")
    assert idx["serial"] is True
    assert idx["episode_structure"] == "serial_episode"
    assert idx["serial_basis"]["source"] == "episode_structure"
    on_disk = json.loads((tmp_path / "00_brief/index.json").read_text(encoding="utf-8"))
    assert on_disk["serial"] is True and on_disk["serial_basis"]["basis"]


def test_stage_bridge_is_serial_derives_without_flag(tmp_path):
    import stage_bridge

    write_project(tmp_path, gpr=SERIAL_GPR, index={"ready": True})
    assert stage_bridge._is_serial(tmp_path) is True
    badge = stage_bridge._serial_continuity(tmp_path)
    assert badge["serial"] is True and badge["bible_present"] is False
    assert "series_bible_missing" in badge["warning_kinds"]


def test_sc07_fires_on_derived_serial_and_needs_field_form(tmp_path):
    from cp2 import stage_gate

    write_project(tmp_path, gpr=SERIAL_GPR, index={"ready": True})
    story = tmp_path / "01_story"
    story.mkdir()
    (story / "SYN-01.md").write_text(
        "# SYN\n로그라인: 서윤이 가게를 지킨다\n<!-- STK: 주석 -->\nantagonist라는 단어만 있다\n",
        encoding="utf-8")
    codes = [f["code"] for f in stage_gate.check_script(tmp_path)]
    assert codes.count("SC07") == 3
    (story / "SYN-01.md").write_text(
        "# SYN\n로그라인: 서윤이 가게를 지킨다\nSTK: 가게\nantagonist: 임대료\nEPQ-01: 누가 바꿨나\n",
        encoding="utf-8")
    assert "SC07" not in [f["code"] for f in stage_gate.check_script(tmp_path)]
