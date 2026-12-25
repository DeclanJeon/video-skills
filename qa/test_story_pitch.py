"""DES-71: story pitch cards — validate, render, select, persist, summary."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "video-preproduction-skills" / "scripts")]

import story_pitch as sp  # noqa: E402


def card(cid: str, conflict: str, **kw) -> dict:
    base = {
        "id": cid, "title": "카드 " + cid.replace("PITCH-", ""), "logline": f"{cid}: 막내가 판을 뒤집는다", "first_3s": "보고서를 넘기는 손 클로즈업",
        "emotion_flow": ["억울함", "참음", "통쾌함"], "ending": {"type": "up", "cost": "팀에서 외톨이가 된다"},
        "key_scene": "회의실에서 회의록을 내미는 순간", "message": "증거는 목소리보다 크다", "central_conflict": conflict,
        "evidence_refs": [], "carry": "보고서가 컷 경계를 넘어간다", "exclusions": ["폭력"],
    }
    base.update(kw)
    return base


def pitches(n: int = 2) -> dict:
    conflicts = ["막내 대 팀장(보고서)", "막내 대 선배(회식 자리)", "막내 대 부서 문화(침묵)", "막내 대 인사팀"]
    return {"schema": "story-pitches-v1", "story_mode": "drama", "length_tier": "micro",
            "cards": [card("PITCH-" + "ABCD"[i], conflicts[i]) for i in range(n)], "selection": None}


def codes(findings: list[dict]) -> list[str]:
    return [f["code"] for f in findings]


def test_valid_pitches_pass():
    assert sp.validate(pitches(2)) == [] and sp.validate(pitches(3)) == []


@pytest.mark.parametrize("n", [0, 1, 4])
def test_card_count_must_be_two_or_three(n):
    data = pitches(max(n, 1))
    data["cards"] = [card("PITCH-" + "ABCD"[i], f"갈등 {i}") for i in range(n)]
    assert "PC02" in codes(sp.validate(data))
    sp.render(data)                                       # never raises


def test_duplicate_central_conflict_is_pc03():
    data = pitches(2)
    data["cards"][1]["central_conflict"] = "  막내 대 팀장 (보고서)!! "
    assert "PC03" in codes(sp.validate(data))


@pytest.mark.parametrize("field", ["id", "title", "logline", "first_3s", "emotion_flow", "key_scene", "message", "central_conflict"])
def test_missing_or_empty_field_is_pc04(field):
    data = pitches(2)
    data["cards"][0][field] = [] if field == "emotion_flow" else ""
    got = [f for f in sp.validate(data) if f["code"] == "PC04"]
    assert got and field in got[0]["message"]


def test_emotion_flow_needs_two_steps_and_ending_fields():
    data = pitches(2)
    data["cards"][0]["emotion_flow"] = ["통쾌함"]
    data["cards"][1]["ending"] = {"type": "sad", "cost": ""}
    msgs = " ".join(f["message"] for f in sp.validate(data) if f["code"] == "PC04")
    assert "emotion_flow" in msgs and "ending.type" in msgs and "ending.cost" in msgs


def test_bad_json_is_pc01(tmp_path):
    path = tmp_path / "p.json"
    path.write_text("{bad", encoding="utf-8")
    with pytest.raises(ValueError):
        sp.load_pitches(path)
    assert codes(sp.validate({"schema": "nope"})) == ["PC01"]


def test_render_guided_lists_all_seven_lines_in_order():
    text = sp.render(pitches(2))
    first = text.split("\n\n")[0]
    labels = ["[A]", "한 줄 이야기", "첫 3초", "감정 흐름", "결말 느낌", "핵심 장면", "하고 싶은 말"]
    positions = [first.index(x) for x in labels]
    assert positions == sorted(positions)
    assert "억울함 → 참음 → 통쾌함" in first and "팀에서 외톨이가 된다" in first


def test_render_beginner_trims_and_adds_default_choice_once():
    text = sp.render(pitches(3), mode="beginner")
    assert "핵심 장면" not in text and "하고 싶은 말" not in text
    assert text.count("모르겠음 = 추천으로") == 1


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "scripts/story_pitch.py"), *args], capture_output=True, text=True)


def test_cli_validate_and_render_exit_codes(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(pitches(2), ensure_ascii=False), encoding="utf-8")
    assert run_cli("validate", "--file", str(good)).returncode == 0
    assert "[A]" in run_cli("render", "--file", str(good)).stdout
    bad = pitches(1)
    (tmp_path / "bad.json").write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    proc = run_cli("validate", "--file", str(tmp_path / "bad.json"), "--json")
    assert proc.returncode == 1 and "PC02" in proc.stdout
    proj = tmp_path / "proj"
    (proj / "00_brief").mkdir(parents=True)
    (proj / "00_brief/story-pitches.json").write_text(json.dumps(pitches(2), ensure_ascii=False), encoding="utf-8")
    assert run_cli("validate", "--project", str(proj)).returncode == 0


# ---- Task 3: select / persist / direction-brief axis 4
import direction_brief as db  # noqa: E402


def write(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def test_select_records_selection_fields():
    data = sp.select(pitches(3), "PITCH-B", mix=None, source="choice", raw="B로 해줘")
    sel = data["selection"]
    assert sel["card"] == "PITCH-B" and sel["source"] == "choice" and sel["raw_user_text"] == "B로 해줘" and sel["mix"] is None
    assert sel["selected_at"] and sp.validate(data) == []


def test_select_unknown_card_leaves_file_untouched(tmp_path):
    path = write(tmp_path / "p.json", pitches(2))
    before = path.read_bytes()
    proc = run_cli("select", "--file", str(path), "--card", "PITCH-Z", "--source", "choice", "--raw", "Z")
    assert proc.returncode == 1 and "PC05" in proc.stdout + proc.stderr
    assert path.read_bytes() == before


def test_mix_overrides_named_fields_only():
    data = sp.select(pitches(3), "PITCH-A", mix="PITCH-C:ending,PITCH-B:first_3s", source="choice", raw="섞기")
    assert data["selection"]["mix"] == {"ending": "PITCH-C", "first_3s": "PITCH-B"}
    summary = sp.card_summary(data)
    assert "카드 A" in summary                               # the base card still names the story


@pytest.mark.parametrize("mix", ["PITCH-C", "PITCH-C:nothing", "PITCH-Z:ending", "PITCH-C:ending,"])
def test_bad_mix_grammar_is_pc05(mix):
    with pytest.raises(ValueError) as err:
        sp.select(pitches(3), "PITCH-A", mix=mix, source="choice", raw="x")
    assert "PC05" in str(err.value)


def test_delegated_requires_rule_and_assumed_is_rejected():
    with pytest.raises(ValueError):
        sp.select(pitches(2), "PITCH-A", mix=None, source="delegated", raw="알아서")
    assert sp.select(pitches(2), "PITCH-A", mix=None, source="delegated", raw="알아서", rule="4")["selection"]["rule"] == "4"
    with pytest.raises(ValueError):
        sp.select(pitches(2), "PITCH-A", mix=None, source="assumed", raw="x")


def test_select_before_project_exists_then_persist(tmp_path):
    tmp_file = write(tmp_path / "tmp" / "p.json", pitches(3))
    assert run_cli("select", "--file", str(tmp_file), "--card", "PITCH-A", "--source", "choice", "--raw", "A로 해줘").returncode == 0
    proj = tmp_path / "proj"
    proj.mkdir()
    subprocess.run([sys.executable, str(ROOT / "scripts/direction_brief.py"), "init", "--project", str(proj), "--request", "회사 이야기 쇼츠"],
                   check=True, capture_output=True)
    assert "subject_message" in json.loads(db.brief_path(proj).read_text(encoding="utf-8"))["open_axes"]
    proc = run_cli("persist", "--file", str(tmp_file), "--project", str(proj))
    assert proc.returncode == 0, proc.stderr
    brief = json.loads(db.brief_path(proj).read_text(encoding="utf-8"))
    axis = brief["axes"]["subject_message"]
    assert axis["source"] == "choice" and axis["structured"]["pitch_ref"] == "00_brief/story-pitches.json#PITCH-A"
    assert axis["value"].startswith("카드 A") and axis["evidence"] == ["A로 해줘"]
    assert "subject_message" not in brief["open_axes"]
    assert brief["history"][-1]["axis"] == "subject_message" and brief["history"][-1]["source"] == "choice"
    assert sp.pitches_path(proj).is_file()


def test_persist_refuses_overwrite_without_force(tmp_path):
    proj = tmp_path / "proj"
    write(sp.pitches_path(proj), pitches(2))
    other = write(tmp_path / "o.json", pitches(3))
    assert run_cli("persist", "--file", str(other), "--project", str(proj)).returncode == 1
    assert run_cli("persist", "--file", str(other), "--project", str(proj), "--force").returncode == 0
    assert len(json.loads(sp.pitches_path(proj).read_text(encoding="utf-8"))["cards"]) == 3


def test_select_with_project_but_no_brief_reports_absent(tmp_path):
    proj = tmp_path / "proj"
    write(sp.pitches_path(proj), pitches(2))
    proc = run_cli("select", "--project", str(proj), "--card", "PITCH-B", "--source", "explicit", "--raw", "내가 쓴 이야기")
    assert proc.returncode == 0 and "absent" in proc.stdout
    assert json.loads(sp.pitches_path(proj).read_text(encoding="utf-8"))["selection"]["source"] == "explicit"


# ---- Task 4: summary card
import importlib.util  # noqa: E402


def _lint_fixtures():
    path = ROOT / "video-preproduction-skills/tests/test_story_lint.py"
    spec = importlib.util.spec_from_file_location("_story_lint_fixtures", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("_story_lint_fixtures", mod)
    spec.loader.exec_module(mod)
    return mod


def test_summary_contains_flow_turning_point_ending_and_lint_line(tmp_path):
    fx = _lint_fixtures()
    root = fx.clean(tmp_path)
    s = sp.build_summary(root)
    assert s["duration_s"] == 58 and s["scene_count"] == 3
    assert [x["label"] for x in s["flow"]][:3] == ["훅", "고조", "반전"] and s["flow"][1]["start"] == 12.0 and s["flow"][1]["end"] == 30.0
    assert s["turning_point"]["beat"] == "B03" and "회의록" in s["turning_point"]["text"] and s["turning_point"]["t"] == 30.0
    assert s["ending"]["type"] == "up" and "빈 회의실" in s["ending"]["final_image"]
    assert s["structure_line"].startswith("구조 점검:")
    text = "\n".join(s["lines"])
    for needle in ("이야기 확정 —", "흐름 :", "전환점:", "결말 :", "구조 점검:", "58초", "3장면"):
        assert needle in text, needle


def test_summary_prefers_selected_card_title(tmp_path):
    fx = _lint_fixtures()
    root = fx.clean(tmp_path)
    write(sp.pitches_path(root), sp.select(pitches(2), "PITCH-B", mix=None, source="choice", raw="B"))
    assert sp.build_summary(root)["title"] == "카드 B"


def test_summary_uses_plt_emotion_label_when_present(tmp_path):
    fx = _lint_fixtures()
    root = fx.clean(tmp_path, plt=fx.PLT.replace("function: escalation\n", "function: escalation\nemotion: 억울함\n"))
    assert sp.build_summary(root)["flow"][1]["label"] == "억울함"


def test_summary_on_empty_or_legacy_project(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    s = sp.build_summary(empty)
    assert len(s["lines"]) == 1 and "찾지 못했다" in s["lines"][0]
    fx = _lint_fixtures()
    legacy = fx.make_project(tmp_path / "legacy", raw_syn="## 로그라인\nx\n", plt="## B01\nscene: S01\n", scr="## S01\n- D001: a\n")
    ls = sp.build_summary(legacy)
    assert ls["lines"] == [ls["structure_line"]] and ls["structure_line"].startswith("구조 점검:")
    assert run_cli("summary", "--project", str(empty)).returncode == 0


def test_summary_json_matches_lines(tmp_path):
    fx = _lint_fixtures()
    root = fx.clean(tmp_path)
    proc = run_cli("summary", "--project", str(root), "--json")
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["lines"] == sp.build_summary(root)["lines"]
    assert run_cli("summary", "--project", str(root)).stdout.strip().splitlines() == sp.build_summary(root)["lines"]


# ---- Task 6: docs, routing row, prompt-guide card
def test_root_skill_documents_story_pitch_and_script_row():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "story_pitch.py" in text and "DES-71" in text
    assert len([ln for ln in text.splitlines() if ln.startswith("| 각본·시놉·플롯만 |")]) == 1
    assert "종료점 `script`" in text


def test_story_first_card_has_sections_and_verify_blocks():
    card = (ROOT / "prompt-guides/cards/story-first.md").read_text(encoding="utf-8")
    for section in ("복붙 문장", "반드시 들어가야 하는 말", "선택 문구"):
        assert f"## {section}" in card
    assert card.count("<!-- verify:") >= 1
    readme = (ROOT / "prompt-guides/README.md").read_text(encoding="utf-8")
    assert "cards/story-first.md" in readme


def test_story_writer_skill_mentions_story_pitches():
    assert "story-pitches.json" in (ROOT / "video-preproduction-skills/story-writer/SKILL.md").read_text(encoding="utf-8")


def test_prompt_guides_verify_passes():
    proc = subprocess.run([sys.executable, str(ROOT / "prompt-guides/verify.py"), "-q"], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
