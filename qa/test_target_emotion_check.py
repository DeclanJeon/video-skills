"""DES-62 E3: a project has one target emotion; planning data is checked against it with warnings only."""
import csv
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "scripts"), str(_ROOT / "video-preproduction-skills" / "scripts")]

import direction_matrix as dm  # noqa: E402
import target_emotion_check as te  # noqa: E402
from cp2.ledger import Ledger  # noqa: E402

EM = dm.load_direction_indexes()["emotion"]
AL = te.load_aliases()


def syn(target, promise="초반 약속과 결말 보상"):
    block = f"\n## target_emotion\n\n```json\n{json.dumps(target, ensure_ascii=False)}\n```\n" if target is not None else ""
    return f"# SYN\n\n## 로그라인\n인물이 원한다\n{block}\n## 약속과 보상\n\n{promise}\n"


def norm(t):
    return te.normalize(t, EM, AL)


def codes(f):
    return [x["code"] for x in f]


def test_audience_labels_resolve_to_a_family_and_unknown_labels_are_reported():
    t, f = norm({"audience_label": "카타르시스", "intensity": 4})
    assert t["family"] == "joy" and f == []
    assert codes(norm({"audience_label": "행복"})[1]) == ["TE01"]


def test_single_value_rule_lists_and_conflicting_keys_are_te01():
    assert codes(norm([{"family": "joy"}, {"family": "anger"}])[1]) == ["TE01"]
    assert "TE01" in codes(norm({"id": "EMO-09", "family": "joy"})[1])
    assert norm({"id": "EMO-09", "audience_label": "눈물"})[1] == []        # id + label is allowed: the label only names the id


@pytest.mark.parametrize("bad", [{"id": "EMO-99"}, {"family": "boredom"}, {"family": "joy", "intensity": 9}, {"family": "joy", "intensity": True}, "x"])
def test_invalid_targets_are_te01(bad):
    assert "TE01" in codes(norm(bad)[1])


def test_absent_target_is_not_a_finding():
    assert norm(None) == (None, [])


@pytest.fixture
def proj(tmp_path, monkeypatch):
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    (tmp_path / "04_board").mkdir()
    return tmp_path


def build(proj, target, emotions, promise="초반 약속과 결말 보상", dnt=None):
    book = Ledger.load(proj)
    p = proj / "SYN.md"
    p.write_text(syn(target, promise), encoding="utf-8")
    book.register("SYN", p, len(book.artifacts.get("SYN", [])) + 1, [])
    if dnt is not None:
        d = proj / "DNT.md"
        d.write_text(dnt, encoding="utf-8")
        book.register("DNT", d, len(book.artifacts.get("DNT", [])) + 1, [])
    with (proj / "04_board/index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cut", "emotion_id"])
        w.writeheader()
        for i, e in enumerate(emotions, 1):
            w.writerow({"cut": f"S01-C{i:02d}", "emotion_id": e})


def test_te02_family_and_pad_distance(proj):
    build(proj, {"id": "EMO-08"}, ["EMO-07", "EMO-08"])                       # ends exactly on the target
    assert te.check_project(proj) == []
    build(proj, {"id": "EMO-08"}, ["EMO-08", "EMO-05"])                       # ends in panic: far in PAD space
    assert "TE02" in codes(te.check_project(proj)) and "PAD space" in te.check_project(proj)[0]["message"]


def test_te02_falls_back_to_family_when_only_a_family_is_given(proj):
    build(proj, {"family": "joy"}, ["EMO-05"])
    f = te.check_project(proj)
    assert codes(f) == ["TE02"] and "PAD not used" in f[0]["message"]
    build(proj, {"family": "fear"}, ["EMO-05"])
    assert te.check_project(proj) == []


def test_te03_needs_promise_and_payoff_content(proj):
    build(proj, {"family": "fear"}, ["EMO-05"], promise="")
    assert "TE03" in codes(te.check_project(proj))


def test_te04_dnt_scene_notes(proj):
    dnt = "## S01\n\n1. 장면 목표와 관객이 느낄 것:\n\n## S02\n\n1. 장면 목표와 관객이 느낄 것: 설렘\n"
    build(proj, {"family": "anger"}, ["EMO-01"], dnt=dnt)
    f = te.check_project(proj)
    assert ("TE04", "info") in [(x["code"], x["severity"]) for x in f] and any("last scene" in x["message"] for x in f)
    build(proj, {"family": "anger"}, ["EMO-01"], dnt="## S01\n\n1. 장면 목표와 관객이 느낄 것: 분노\n")
    assert te.check_project(proj) == []


def test_missing_syn_or_bad_json_never_crashes(proj):
    assert te.check_project(proj) == []
    book = Ledger.load(proj)
    p = proj / "SYN.md"
    p.write_text("# SYN\n\n## target_emotion\n\n```json\n{bad\n```\n", encoding="utf-8")
    book.register("SYN", p, 1, [])
    (proj / "04_board/index.csv").write_text("cut,emotion_id\n", encoding="utf-8")
    assert codes(te.check_project(proj)) == ["TE01"]


def test_no_target_means_no_checks_at_all(proj):
    build(proj, None, ["EMO-05"])
    assert te.check_project(proj) == []
