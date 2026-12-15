"""DES-62 §4.18: design-doc status lifecycle and approval records."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import design_doc_status_check as dd  # noqa: E402


def doc(tmp_path, status, rows=None, name="90-x.md"):
    body = f"# t\n\n- 문서 ID: `DES-90` · 상태: `{status}`\n"
    if rows is not None:
        body += "\n## 승인 기록\n\n| 날짜 | 전이 | 승인자 | 근거 | 비고 |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n"
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return dd.check_doc(p)


def codes(rec):
    return {f["code"] for f in rec["findings"]}


NEW = "| 2026-12-14 | (신규) → `draft` | agent | 요청 | |"
REV = "| 2026-12-14 | `draft` → `review` | agent | QA 보고서 | |"
APR = "| 2026-12-14 | `review` → `approved` | user | 사용자가 설계 승인 | |"
ACT = "| 2026-12-15 | `approved` → `active` | agent | 커밋 1a2b3c4d, 테스트 통과 | |"


def test_legacy_aliases_are_normalized():
    assert dd.normalize("draft-r3") == ("draft", 3) and dd.normalize("active-r5") == ("active", 5) and dd.normalize("active") == ("active", None)


def test_document_without_record_is_legacy_not_a_failure(tmp_path):
    r = doc(tmp_path, "active")
    assert r["legacy_unrecorded"] is True and r["findings"] == []
    assert doc(tmp_path, "draft-r1")["legacy_unrecorded"] is False


def test_unknown_status_is_a_warning(tmp_path):
    r = doc(tmp_path, "validated")
    assert codes(r) == {"DD01"} and r["findings"][0]["severity"] == "warning"


def test_complete_lifecycle_passes(tmp_path):
    assert doc(tmp_path, "active", [NEW, REV, APR, ACT])["findings"] == []
    assert doc(tmp_path, "approved", [NEW, REV, APR])["findings"] == []


def test_status_must_match_last_transition(tmp_path):
    assert "DD03" in codes(doc(tmp_path, "active", [NEW, REV, APR]))


def test_approved_without_any_transition_row_is_rejected(tmp_path):
    assert "DD02" in codes(doc(tmp_path, "approved", []))


def test_forbidden_and_discontinuous_transitions(tmp_path):
    skip = "| 2026-12-14 | `draft` → `active` | agent | 커밋 1a2b3c4d | |"
    assert "DD05" in codes(doc(tmp_path, "active", [NEW, skip]))
    gap = "| 2026-12-14 | `review` → `approved` | user | 승인 요지 | |"
    assert "DD05" in codes(doc(tmp_path, "approved", [NEW, gap]))


def test_active_needs_commit_or_report_evidence(tmp_path):
    bare = "| 2026-12-15 | `approved` → `active` | agent | 구현했음 | |"
    assert "DD04" in codes(doc(tmp_path, "active", [NEW, REV, APR, bare]))
    report = "| 2026-12-15 | `approved` → `active` | agent | docs/superpowers/plans/e-acceptance-report.md | |"
    assert "DD04" not in codes(doc(tmp_path, "active", [NEW, REV, APR, report]))


def test_superseded_needs_a_successor(tmp_path):
    act = [NEW, REV, APR, ACT]
    bad = "| 2026-12-20 | `active` → `superseded` | agent | 대체됨 | |"
    good = "| 2026-12-20 | `active` → `superseded` | agent | DES-95로 대체 | |"
    assert "DD06" in codes(doc(tmp_path, "superseded", act + [bad]))
    assert "DD06" not in codes(doc(tmp_path, "superseded", act + [good]))


def test_user_approval_row_needs_evidence(tmp_path):
    empty = "| 2026-12-14 | `review` → `approved` | user |  | |"
    assert "DD07" in codes(doc(tmp_path, "approved", [NEW, REV, empty]))


def test_rows_without_a_transition_are_ignored(tmp_path):
    note = "| 2026-12-14 | `review` 중 수정 | agent | QA 반영 | |"
    assert doc(tmp_path, "review", [NEW, REV, note])["findings"] == []


def test_real_design_docs_have_no_errors_and_index_lists_them(tmp_path):
    res = dd.check()
    assert res["errors"] == 0
    text = dd.index_text(res)
    assert "61-direction-realization-loop.md" in text and "62-shortform-planning-structure-and-delivery-gaps.md" in text
    assert any(line.startswith("| 61-direction-realization-loop.md | active") for line in text.splitlines())
